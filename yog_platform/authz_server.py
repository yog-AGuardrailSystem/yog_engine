"""Loopback authorization service for the MCP gateway: ``Gateway.authorize`` plus post-call obligations.

Only the trusted gateway process may call it (bearer token, loopback address).  It never receives downstream
credentials and never forwards anything.  Every failure answers with a refusal.
"""
from __future__ import annotations

import contextvars
import hmac
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler
from typing import Optional

from .approvals import ApprovalManager
from .delegation import Principal
from .gateway import Gateway, Refusal
from .partial_eval import visible_tools
from .pdp import InProcessPDP
from .sidecar import BoundedHTTPServer, Sidecar

MAX_AUTHORIZE_BODY = 1 << 20
MAX_COMPLETE_BODY = 8 << 20
CALL_TTL = 120.0               # must exceed the gateway's upstream call timeout
MAX_PENDING = 1024

_principal: "contextvars.ContextVar[Optional[Principal]]" = contextvars.ContextVar("yog_principal", default=None)


def _refusal(reason: str) -> dict:
    return {"status": "denied", "decision": "DENY", "reason": reason}


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


class AuthzService:
    def __init__(self, sidecar: Sidecar, *, tools: Optional[dict] = None, env: Optional[dict] = None,
                 schema=None):
        self.sidecar = sidecar
        self._gateway = Gateway(InProcessPDP(sidecar), tools=tools, env=env, schema=schema, audit=sidecar.audit,
                                approvals=ApprovalManager(secrets.token_bytes(32)),
                                principal_provider=lambda _agent: _principal.get())
        self._pending: dict = {}             # call_id -> (expires_at, actor, handlers)
        self._lock = threading.Lock()

    def authorize(self, body: dict) -> dict:
        actor, tool, arguments = body.get("actor"), body.get("tool"), body.get("arguments")
        scopes, user, tenant = body.get("scopes", []), body.get("user"), body.get("tenant")
        token = body.get("approval_token")
        if not (isinstance(actor, str) and actor and isinstance(tool, str) and tool
                and isinstance(arguments, dict) and _strings(scopes)
                and all(v is None or isinstance(v, str) for v in (user, tenant, token))):
            return _refusal("malformed authorize request")
        if tenant:
            scopes = [*scopes, f"tenant:{tenant}"]
        with self._lock:
            self._purge()
            if len(self._pending) >= MAX_PENDING:
                return _refusal("OVERLOADED")
        reset = _principal.set(Principal(actor, frozenset(scopes), user or None))
        try:
            auth = self._gateway.authorize(actor, tool, arguments, token)
        finally:
            _principal.reset(reset)
        if self.sidecar.audit is not None:           # who asked; the decision record has the policy hash
            try:
                self.sidecar.audit.append({"kind": "authz", "actor": actor, "user": user, "tenant": tenant,
                                           "tool": tool, "request_hash": auth.request_hash,
                                           "status": auth.status, "decision": auth.decision})
            except OSError:
                return _refusal("the audit log is not writable")
        reply = {"status": auth.status, "decision": auth.decision, "reason": auth.reason,
                 "request_hash": auth.request_hash, "approval": auth.approval, "call_id": "",
                 "restrict_output": False}
        if auth.status == "allowed" and auth.after:
            call_id = secrets.token_hex(16)
            with self._lock:
                self._pending[call_id] = (time.monotonic() + CALL_TTL, actor, list(auth.after))
            reply["call_id"] = call_id
            reply["restrict_output"] = any(o.get("name") == "max_output_bytes" for o in auth.obligations)
        return reply

    def complete(self, body: dict) -> dict:
        call_id, actor, text = body.get("call_id"), body.get("actor"), body.get("text")
        if not (isinstance(call_id, str) and isinstance(actor, str) and isinstance(text, str)):
            return _refusal("malformed complete request")
        with self._lock:
            self._purge()
            entry = self._pending.get(call_id)
            if entry is None or entry[1] != actor:
                return _refusal("unknown or expired call")
            del self._pending[call_id]
        try:
            for handler in entry[2]:
                text = handler(text)
        except Refusal as exc:
            return _refusal(str(exc))
        return {"status": "allowed", "text": text}

    def visible(self, body: dict) -> dict:
        actor, names = body.get("actor"), body.get("tools")
        if not (isinstance(actor, str) and _strings(names)):
            return {"tools": []}
        loaded = self.sidecar.manager.current          # only the source text is read; no engine lease needed
        if loaded is None:
            return {"tools": []}
        return {"tools": visible_tools(loaded.policy_text, names, action="run_tool", actor=actor)}

    def _purge(self) -> None:          # caller holds the lock
        now = time.monotonic()
        for key in [k for k, v in self._pending.items() if v[0] < now]:
            del self._pending[key]


def make_authz_server(service: AuthzService, token: str, host: str = "127.0.0.1", port: int = 0,
                      *, max_connections: int = 128) -> BoundedHTTPServer:
    from .auth import is_loopback_host

    if not is_loopback_host(host):
        raise ValueError("the authorization service only binds to loopback")
    if len(token) < 32:
        raise ValueError("the authorization token must be at least 32 characters")
    expected = f"Bearer {token}".encode("utf-8")
    routes = {"/v1/authorize": (service.authorize, MAX_AUTHORIZE_BODY),
              "/v1/complete": (service.complete, MAX_COMPLETE_BODY),
              "/v1/visible": (service.visible, MAX_AUTHORIZE_BODY)}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True
        timeout = 30

        def log_message(self, *args):
            pass

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if status != 200:
                self.close_connection = True
                self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self) -> bool:
            given = (self.headers.get("Authorization") or "").encode("utf-8", "replace")
            if hmac.compare_digest(given, expected):
                return True
            self._send(401, _refusal("unauthorized"))
            return False

        def do_GET(self):
            if not self._authorized():
                return
            ok = self.path == "/healthz" and service.sidecar.manager.current is not None
            self._send(200 if ok else 503, {"ok": ok})

        def do_POST(self):
            if not self._authorized():
                return
            route = routes.get(self.path)
            if route is None:
                return self._send(404, _refusal("not found"))
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 <= length <= route[1]:
                    return self._send(413, _refusal("request too large"))
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    return self._send(400, _refusal("request must be a JSON object"))
                reply = route[0](body)
            except Exception as exc:                     # never let a bug become an allow
                return self._send(500, _refusal(f"internal error: {type(exc).__name__}"))
            self._send(200, reply)

    return BoundedHTTPServer((host, port), Handler, max_connections=max_connections,
                             on_reject=lambda: service.sidecar.metrics.inc("connections_rejected"))
