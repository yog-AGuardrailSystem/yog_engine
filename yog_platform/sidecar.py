"""The sidecar: an HTTP service that hosts the engine and answers check requests.

Safety rules, in order of importance:

1. **Fail closed.** Any error, timeout, missing policy or internal exception produces a response whose
   ``decision`` is ``DENY`` and which carries an ``error``.  A client that only reads ``decision`` can never be
   tricked into allowing by a failure.
2. **Every decision is audited** (hashes only).  If the audit record cannot be written, the request is denied.
3. A decision is cached only when it is safe to reuse (see ``cache.py``); a policy swap clears the cache.
4. Bodies are limited to 1 MiB.

Endpoints are listed in docs/INTERFACES.md section 6.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from urllib.parse import urlsplit

from .approvals import request_hash
from .audit import AuditLog
from .auth import (
    SCOPE_ADMIN_READ,
    SCOPE_CHECK,
    SCOPE_METRICS_READ,
    SCOPE_RELOAD,
    AuthConfig,
    TlsConfig,
)
from .cache import DecisionCache
from .engine import EngineError, EngineOverloadError, EngineTimeoutError
from .policy import PolicyError, PolicyManager
from .telemetry import Histogram, make_span

MAX_BODY = 1 << 20


def _deny(message: str, status: int = 500, **extra) -> tuple[int, dict]:
    body = {"decision": "DENY", "reason": message, "obligations": [], "error": {"message": message}}
    body.update(extra)
    return status, body


_VALID_DECISIONS = frozenset(("ALLOW", "DENY", "REQUIRE_APPROVAL"))


def _validate_engine_result(result) -> None:
    """Reject malformed backend results instead of passing them through to clients."""
    if not isinstance(result, dict):
        raise TypeError(f"engine returned {type(result).__name__}, expected dict")
    if "error" in result:
        return
    decision = result.get("decision")
    if not isinstance(decision, str) or decision not in _VALID_DECISIONS:
        raise ValueError("engine returned an invalid decision")
    obligations = result.get("obligations")
    if not isinstance(obligations, list):
        raise ValueError("engine returned malformed obligations")
    for obligation in obligations:
        if (not isinstance(obligation, dict)
                or not isinstance(obligation.get("name"), str)
                or not isinstance(obligation.get("args"), list)):
            raise ValueError("engine returned a malformed obligation")


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.counts: dict[str, int] = {}
        self.latency = Histogram()            # seconds to decide one request

    def inc(self, name: str, by: int = 1) -> None:
        with self._lock:
            self.counts[name] = self.counts.get(name, 0) + by

    def render(self, extra: dict) -> str:
        with self._lock:
            counts = dict(self.counts)
        lines = []
        for name in sorted(counts):
            lines.append(f"yog_{name}_total {counts[name]}")
        for name in sorted(extra):
            lines.append(f"yog_{name} {extra[name]}")
        lines.append(self.latency.prometheus("yog_decision_seconds"))
        return "\n".join(lines) + "\n"


class Sidecar:
    def __init__(self, manager: PolicyManager, *, audit: Optional[AuditLog] = None,
                 cache: Optional[DecisionCache] = None, trusted_bundle_dir: Optional[str] = None,
                 shadow: bool = False, decision_log=None, trace_exporter=None,
                 auth: Optional[AuthConfig] = None):
        self.manager = manager
        self.decision_log = decision_log      # a yog_platform.decision_log.DecisionLog, optional
        self.trace_exporter = trace_exporter  # a yog_platform.telemetry.OtlpTraceExporter, optional
        self.auth = auth                      # a yog_platform.auth.AuthConfig, optional
        self.shadow = shadow          # decide and audit as usual, but answer ALLOW (see handle_check)
        self.audit = audit
        self.cache = cache
        self.metrics = Metrics()
        self._bundle_dir = trusted_bundle_dir

    # -- core ---------------------------------------------------------------
    def handle_check(self, body: bytes) -> tuple[int, dict]:
        self.metrics.inc("requests")
        started_ns = time.time_ns()
        started = time.perf_counter()
        try:
            status, reply = self._check(body)
        except Exception as exc:                                  # never let a bug become an allow
            self.metrics.inc("internal_errors")
            status, reply = _deny(f"internal error: {type(exc).__name__}")
        elapsed_ns = int((time.perf_counter() - started) * 1e9)
        self.metrics.latency.observe(elapsed_ns / 1e9)
        final_status, final_reply = (self._as_shadow(status, reply) if self.shadow else (status, reply))
        if self.trace_exporter is not None:
            try:
                err = final_reply.get("error", {}).get("message") if final_status >= 500 and isinstance(final_reply.get("error"), dict) else None
                self.trace_exporter.record(make_span(
                    "yog.check",
                    start_ns=started_ns,
                    end_ns=started_ns + max(elapsed_ns, 1),
                    attributes={
                        "yog.decision": final_reply.get("decision"),
                        "yog.policy_hash": final_reply.get("policy_hash"),
                        "yog.cached": final_reply.get("cached"),
                        "yog.shadow": self.shadow,
                        "http.status_code": final_status,
                    },
                    error_message=err,
                ))
            except Exception:
                pass  # observability only
        return final_status, final_reply

    def _as_shadow(self, status: int, reply: dict) -> tuple[int, dict]:
        """Shadow mode: report what the policy decided, but tell the caller to proceed.  The real answer stays in
        ``shadow_decision``; obligations are dropped because nothing is being enforced."""
        real = reply.get("decision", "DENY")
        self.metrics.inc("shadow_would_" + {"DENY": "deny", "REQUIRE_APPROVAL": "approve"}.get(real, "allow"))
        out = dict(reply)
        out.update(decision="ALLOW", shadow_decision=real, enforced=False, obligations=[],
                   reason="shadow mode: " + str(reply.get("reason", "")))
        return 200, out

    def _check(self, body: bytes) -> tuple[int, dict]:
        started = time.perf_counter()
        if len(body) > MAX_BODY:
            self.metrics.inc("rejected")
            return _deny("request is larger than 1 MiB", 413)
        try:
            request = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            self.metrics.inc("rejected")
            return _deny("request is not valid JSON", 400)
        if not isinstance(request, dict):
            self.metrics.inc("rejected")
            return _deny("request must be a JSON object", 400)

        # Take a lease on the snapshot so a concurrent reload cannot close its engine while this
        # request is still evaluating against it.
        loaded = self.manager.acquire_current()
        if loaded is None:
            self.metrics.inc("no_policy")
            return _deny("no policy is loaded", 503)
        try:
            return self._evaluate_loaded(loaded, request, started)
        finally:
            self.manager.release(loaded)

    def _audit_error(self, loaded, request: dict, reason_code: str = "ENGINE_FAULT") -> None:
        if self.audit is None:
            return
        try:
            self.audit.append({
                "request_hash": request_hash(request),
                "policy_hash": loaded.policy_hash,
                "state_version": request.get("state", {}).get("version")
                    if isinstance(request.get("state"), dict) else None,
                "decision": "DENY", "obligations": [], "cached": False,
                "error": True, "reason_code": reason_code, "shadow": self.shadow,
            })
        except OSError:
            self.metrics.inc("audit_failures")    # reply is already DENY; nothing ran

    def _finish_engine_error(self, loaded, request: dict, status: int, reply: dict,
                             started: float) -> tuple[int, dict]:
        record_hash = request_hash(request)
        if self.decision_log is not None:
            try:
                self.decision_log.write(self.decision_log.entry(
                    request, reply, request_hash=record_hash, policy_hash=loaded.policy_hash,
                    policy_version=loaded.policy_version,
                    duration_ns=int((time.perf_counter() - started) * 1e9)))
            except Exception:
                self.metrics.inc("decision_log_failures")      # observability only: the decision stands
        out = dict(reply)
        out.update(policy_hash=loaded.policy_hash, request_hash=record_hash, cached=False)
        if isinstance(request.get("request_id"), str):
            out["request_id"] = request["request_id"]
        self.metrics.inc("decisions_deny")
        return status, out

    def _evaluate_loaded(self, loaded, request: dict, started: float) -> tuple[int, dict]:
        cached = self.cache.get(request, loaded.policy_hash) if self.cache else None
        if cached is not None:
            result, from_cache = cached, True
            self.metrics.inc("cache_hits")
        else:
            try:
                result = loaded.engine.check(request)
                _validate_engine_result(result)
            except EngineError as exc:
                self.metrics.inc("engine_errors")
                code = "ENGINE_FAULT"
                if isinstance(exc, EngineTimeoutError):
                    code = "EVAL_TIMEOUT"
                    self.metrics.inc("eval_timeouts")
                elif isinstance(exc, EngineOverloadError):
                    code = "EVAL_OVERLOAD"
                    self.metrics.inc("eval_overloads")
                status, reply = _deny(f"engine unavailable: {exc}", 503,
                                      policy_hash=loaded.policy_hash)
                self._audit_error(loaded, request, code)       # RFC-U5: overload/timeout must be audited
                return self._finish_engine_error(loaded, request, status, reply, started)
            except Exception as exc:
                self.metrics.inc("internal_errors")
                self._audit_error(loaded, request)             # unexpected backend faults are decisions too
                status, reply = _deny(f"internal error: {type(exc).__name__}", 500,
                                      policy_hash=loaded.policy_hash)
                return self._finish_engine_error(loaded, request, status, reply, started)
            from_cache = False
            if self.cache and "error" not in result:
                self.cache.put(request, loaded.policy_hash, result)

        if "error" in result:                                     # a malformed request: a DENY-shaped reply
            self.metrics.inc("request_errors")
            message = result["error"].get("message", "request error") if isinstance(result["error"], dict) else "request error"
            result = {"decision": "DENY", "reason": message, "obligations": [], "error": result["error"]}
            status = 400
        else:
            status = 200

        state = request.get("state")
        record = {
            "request_hash": request_hash(request),
            "policy_hash": loaded.policy_hash,
            "state_version": state.get("version") if isinstance(state, dict) else None,
            "decision": result.get("decision"),
            "obligations": result.get("obligations", []),
            "cached": from_cache,
            "error": "error" in result,
            "shadow": self.shadow,
        }
        if self.audit is not None:
            try:
                self.audit.append(record)
            except OSError:
                self.metrics.inc("audit_failures")
                return _deny("the audit log is not writable", 503, policy_hash=loaded.policy_hash)

        if self.decision_log is not None:
            try:
                self.decision_log.write(self.decision_log.entry(
                    request, result, request_hash=record["request_hash"], policy_hash=loaded.policy_hash,
                    policy_version=loaded.policy_version, duration_ns=int((time.perf_counter() - started) * 1e9)))
            except Exception:
                self.metrics.inc("decision_log_failures")      # observability only: the decision stands
        out = dict(result)
        out.update(policy_hash=loaded.policy_hash, request_hash=record["request_hash"], cached=from_cache)
        if isinstance(request.get("request_id"), str):
            out["request_id"] = request["request_id"]
        self.metrics.inc("decisions_" + str(out.get("decision", "unknown")).lower())
        return status, out

    def policy_info(self) -> tuple[int, dict]:
        loaded = self.manager.current
        if loaded is None:
            return 503, {"error": {"message": "no policy is loaded"}}
        return 200, {"policy_hash": loaded.policy_hash, "policy_version": loaded.policy_version,
                     "loaded_at": loaded.loaded_at}

    def reload(self, body: bytes) -> tuple[int, dict]:
        try:
            request = json.loads(body)
            doc = request["bundle"] if isinstance(request.get("bundle"), dict) else None
            if doc is None and isinstance(request.get("bundle"), str):
                doc = self._read_bundle(request["bundle"])
            if doc is None:
                return 400, {"error": {"message": "send {\"bundle\": <document or path>}"}}
            loaded = self.manager.load_bundle(doc)
        except PolicyError as exc:
            self.metrics.inc("reload_failures")
            return 422, {"error": {"message": str(exc)}, "kept": self._kept()}
        except (ValueError, KeyError, TypeError, OSError) as exc:
            self.metrics.inc("reload_failures")
            return 400, {"error": {"message": f"bad reload request: {exc}"}, "kept": self._kept()}
        if self.cache:
            self.cache.clear()
        self.metrics.inc("reloads")
        return 200, {"policy_hash": loaded.policy_hash, "policy_version": loaded.policy_version}

    def _kept(self):
        loaded = self.manager.current
        return None if loaded is None else {"policy_hash": loaded.policy_hash, "policy_version": loaded.policy_version}

    def _read_bundle(self, path: str) -> dict:
        import os
        if self._bundle_dir is None:
            raise ValueError("file reloads are disabled (no bundle directory configured)")
        full = os.path.realpath(os.path.join(self._bundle_dir, path))
        root = os.path.realpath(self._bundle_dir)
        if os.path.commonpath([full, root]) != root:
            raise ValueError("bundle path is outside the bundle directory")
        with open(full, encoding="utf-8") as handle:
            return json.load(handle)

    def metrics_snapshot(self) -> tuple:
        """(counters, latency histogram) for the OTLP exporter."""
        with self.metrics._lock:
            counts = dict(self.metrics.counts)
        return counts, self.metrics.latency

    def metrics_text(self) -> str:
        loaded = self.manager.current
        extra = {"policy_loaded": 1 if loaded else 0, "policy_version": loaded.policy_version if loaded else 0}
        if self.audit is not None:
            extra["audit_records"] = self.audit.count
        if self.cache is not None:
            extra["cache_entries"] = len(self.cache._items)
        return self.metrics.render(extra)


class BoundedHTTPServer(ThreadingHTTPServer):
    """``ThreadingHTTPServer`` with a cap on live connections; excess connections are closed unanswered,
    which every client of this service treats as DENY."""

    daemon_threads = True

    def __init__(self, address, handler, *, max_connections: int, on_reject):
        if max_connections < 1:
            raise ValueError("max_connections must be at least 1")
        self._connections = threading.BoundedSemaphore(max_connections)
        self._on_reject = on_reject
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self._connections.acquire(blocking=False):
            self._on_reject()
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._connections.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._connections.release()


def make_server(
    sidecar: Sidecar,
    host: str = "127.0.0.1",
    port: int = 0,
    tls: Optional[TlsConfig] = None,
    *,
    max_connections: int = 256,
) -> ThreadingHTTPServer:
    ssl_context = tls.build_ssl_context() if tls is not None else None

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        # Headers and body are written separately; without TCP_NODELAY a keep-alive reply waits
        # for the client's delayed ACK (~40 ms on Linux).  Found by the A3-2 service sweep.
        disable_nagle_algorithm = True
        timeout = 30                  # an idle keep-alive connection must not hold a connection slot forever

        def setup(self):
            if ssl_context is not None and hasattr(self.request, "do_handshake"):
                self.request.settimeout(5.0)
                self.request.do_handshake()
            super().setup()

        def log_message(self, *args):                              # keep request values out of stderr
            pass

        def _normalized_path(self) -> str:
            raw = urlsplit(self.path).path
            if len(raw) > 1 and raw.endswith("/"):
                raw = raw.rstrip("/")
            return raw

        def _peer_cert(self) -> Optional[dict]:
            if hasattr(self.connection, "getpeercert"):
                try:
                    return self.connection.getpeercert()
                except OSError:
                    return None
            return None

        def _authorize(self, scope: str) -> bool:
            if sidecar.auth is None:
                return True
            allowed, status, reason, _caller = sidecar.auth.authorize(
                scope,
                auth_header=self.headers.get("Authorization"),
                peer_cert=self._peer_cert(),
            )
            if allowed:
                return True
            sidecar.metrics.inc("auth_denied")
            self.close_connection = True
            if status == 401:
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Bearer realm="yog-sidecar"')
                payload = json.dumps({"decision": "DENY", "error": {"message": reason}}).encode("utf-8")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(payload)
            else:
                payload = json.dumps({"decision": "DENY", "error": {"message": reason}}).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(payload)
            return False

        def _send(self, status: int, payload, content_type: str = "application/json") -> None:
            data = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> Optional[bytes]:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self._send(*_deny("request is larger than 1 MiB or has a bad Content-Length", 413))
                self.close_connection = True
                return None
            return self.rfile.read(length)

        def do_POST(self):
            path = self._normalized_path()
            if path == "/v1/check":
                if sidecar.auth is not None and sidecar.auth.require_auth_for_check:
                    if not self._authorize(SCOPE_CHECK):
                        return
                body = self._body()
                if body is None:
                    return
                self._send(*sidecar.handle_check(body))
            elif path == "/v1/policy/reload":
                if not self._authorize(SCOPE_RELOAD):
                    return
                body = self._body()
                if body is None:
                    return
                self._send(*sidecar.reload(body))
            else:
                self._send(404, {"error": {"message": "not found"}})

        def do_GET(self):
            path = self._normalized_path()
            if path == "/v1/policy":
                if not self._authorize(SCOPE_ADMIN_READ):
                    return
                self._send(*sidecar.policy_info())
            elif path == "/healthz":
                ok = sidecar.manager.current is not None
                self._send(200 if ok else 503, {"ok": ok})
            elif path == "/metrics":
                if not self._authorize(SCOPE_METRICS_READ):
                    return
                self._send(200, sidecar.metrics_text(), "text/plain; version=0.0.4")
            else:
                self._send(404, {"error": {"message": "not found"}})

    server = BoundedHTTPServer((host, port), Handler, max_connections=max_connections,
                               on_reject=lambda: sidecar.metrics.inc("connections_rejected"))
    if ssl_context is not None:
        server.socket = ssl_context.wrap_socket(
            server.socket,
            server_side=True,
            do_handshake_on_connect=False,
        )
    return server


def run_in_thread(server: ThreadingHTTPServer) -> threading.Thread:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread
