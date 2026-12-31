"""Engine backends: how the platform talks to the YOG C engine.

Backends implement the same interface (``check(request) -> dict``):

* :class:`YogcEngine` keeps one ``yogc batch-json`` process open and exchanges JSON Lines with it.  It needs
  only the ``yogc`` executable and is the portable default.
* :class:`LibraryEngine` calls the shared library through the Python binding in-process.
* :class:`PooledEngine` runs N independent backends (one per worker thread) behind a bounded queue with
  fail-closed deadlines and overload rejection.  Closing drains in-flight evaluations so an RCU-style
  policy swap can retire the old snapshot safely.

All are fail-closed.  A request-level problem (malformed JSON, an input type error) comes back as
``{"error": {...}}``; an infrastructure fault (crash, hang, closed engine, overload, timeout) raises
:class:`EngineError` (or a subclass).  Either way the caller must treat it as DENY.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import tempfile
import threading
import time
from typing import Optional


class EngineError(Exception):
    """The engine could not give an answer.  Callers must treat this as DENY."""


class EngineTimeoutError(EngineError):
    """An evaluation exceeded its total deadline.  Callers must treat this as DENY."""


class EngineOverloadError(EngineError):
    """The bounded evaluation queue is full.  Callers must treat this as DENY."""


class _PoolItem:
    __slots__ = ("request", "result", "exc", "done", "cancelled", "backend", "lock", "enqueued")

    def __init__(self, request, done: threading.Event, cancelled: bool):
        self.request = request
        self.result = None
        self.exc = None
        self.done = done
        self.cancelled = cancelled
        self.backend = None
        self.enqueued = time.monotonic()
        # Guards (cancelled, backend) between the caller's timeout path and the worker.  The worker
        # publishes its backend before starting the check so a timeout can force-kill exactly that
        # in-flight backend without touching a replacement.
        self.lock = threading.Lock()


class YogcEngine:
    def __init__(self, yogc_path, policy_path: str, *, timeout: float = 5.0):
        # `yogc_path` is the executable, or a command prefix such as [python, script] (used in tests).
        self._yogc = list(yogc_path) if isinstance(yogc_path, (list, tuple)) else [yogc_path]
        self._policy = policy_path
        # `timeout` bounds waiting for the reply.  A request larger than the pipe buffer against
        # a non-reading child can still block in stdin.write(); PooledEngine bounds that case with
        # its total deadline plus kill_now(), or a direct caller can call kill_now() from a thread.
        self._timeout = timeout
        self._lock = threading.Lock()             # serializes checks and close
        self._proc_lock = threading.Lock()        # guards _proc/_closed for lock-free kill_now
        self._proc: Optional[subprocess.Popen] = None
        self._lines: "queue.Queue[Optional[str]]" = queue.Queue()
        self._closed = False
        validate = subprocess.run([*self._yogc, "validate", policy_path], capture_output=True, text=True)
        if validate.returncode != 0:
            raise EngineError(f"the policy does not compile: {(validate.stderr or validate.stdout).strip()}")
        self._start()

    # -- process management ---------------------------------------------------
    def _start(self) -> None:
        with self._proc_lock:
            if self._closed:
                raise EngineError("the engine is closed")
        lines: "queue.Queue[Optional[str]]" = queue.Queue()
        proc = subprocess.Popen([*self._yogc, "batch-json", self._policy], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                encoding="utf-8", bufsize=1)
        with self._proc_lock:
            if self._closed:
                # kill_now() raced the spawn: retire the child instead of publishing it.
                try:
                    proc.kill()
                except OSError:
                    pass
                for stream in (proc.stdin, proc.stdout):
                    try:
                        if stream:
                            stream.close()
                    except OSError:
                        pass
                raise EngineError("the engine is closed")
            self._lines = lines
            self._proc = proc

        def pump(stream, sink):
            for line in stream:
                sink.put(line)
            sink.put(None)                          # end of stream: the process exited

        threading.Thread(target=pump, args=(proc.stdout, lines), daemon=True).start()

    def _kill(self) -> None:
        with self._proc_lock:
            proc, self._proc = self._proc, None
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass
            for stream in (proc.stdin, proc.stdout):
                try:
                    if stream:
                        stream.close()
                except OSError:
                    pass

    # -- public ---------------------------------------------------------------
    def check(self, request: dict) -> dict:
        line = json.dumps(request, ensure_ascii=False, separators=(",", ":"))
        if "\n" in line or "\r" in line:                      # json.dumps never emits these; guard anyway
            raise EngineError("request contains a raw line break")
        with self._lock:
            if self._closed:
                raise EngineError("the engine is closed")
            with self._proc_lock:
                proc = self._proc
                needs_restart = proc is None or proc.poll() is not None
            if needs_restart:
                self._kill()
                self._start()                                  # recover from a crash on the next call
            with self._proc_lock:
                proc = self._proc
                lines = self._lines
                closed = self._closed
            if closed or proc is None:
                raise EngineError("the engine is closed")
            try:
                assert proc.stdin is not None
                proc.stdin.write(line + "\n")
                proc.stdin.flush()
                reply = lines.get(timeout=self._timeout)
            except queue.Empty as exc:
                self._kill()                                   # a hung process is never reused
                raise EngineTimeoutError(
                    f"EVAL_TIMEOUT: the engine did not answer: {type(exc).__name__}") from exc
            except (OSError, ValueError) as exc:
                self._kill()                                   # a broken process is never reused
                raise EngineError(f"the engine did not answer: {type(exc).__name__}") from exc
            if reply is None:
                self._kill()
                raise EngineError("the engine exited")
        try:
            result = json.loads(reply)
        except json.JSONDecodeError as exc:
            raise EngineError("the engine returned malformed output") from exc
        if not isinstance(result, dict):
            raise EngineError("the engine returned malformed output")
        return result

    def close(self) -> None:
        with self._lock:
            with self._proc_lock:
                self._closed = True
            self._kill()

    def kill_now(self) -> None:
        """Force-kill and retire the subprocess without waiting for the request lock.

        Used by the pool when a check exceeds its deadline or when close cannot otherwise drain a
        check blocked on a full pipe (a write has no timeout).  Marking the backend closed ensures a
        concurrent ``check`` cannot restart a fresh process for the abandoned request.
        """
        with self._proc_lock:
            self._closed = True
            proc = self._proc
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass


class LibraryEngine:
    """In-process engine using the ctypes binding (``bindings/python``)."""

    def __init__(self, policy_text: str, *, eval_timeout_ms: Optional[int] = None):
        import yog                                              # the binding package, not the reference
        self._yog = yog
        self._policy = yog.Yog(policy_text)
        self._eval_timeout_ms = eval_timeout_ms
        if eval_timeout_ms is not None:
            self._policy.resource_limits = {"max_millis": eval_timeout_ms}
        self._closed = False

    def check(self, request: dict) -> dict:
        if self._closed:
            raise EngineError("the engine is closed")
        try:
            outcome = self._policy.check_json(request)
        except self._yog.YogEvaluationError as exc:
            message = str(exc)
            if self._eval_timeout_ms is not None and "time limit exceeded" in message:
                raise EngineTimeoutError(f"EVAL_TIMEOUT: {message}") from exc
            return {"error": {"message": message, "line": 0, "column": 0}}
        return {"decision": outcome.decision, "reason": outcome.reason, "matched_line": outcome.matched_line,
                "policy_version": self._policy.policy_version,
                "obligations": [{"name": o.name, "args": list(o.args)} for o in outcome.obligations]}

    def close(self) -> None:
        self._closed = True
        self._policy.close()


class PooledEngine:
    """N isolated engine backends behind a bounded queue.  Fail-closed on overload and timeout.

    The pool routes requests; it never transforms them.  Each worker thread owns one backend
    exclusively, so evaluations have no shared mutable state (determinism + no cross-request
    leak).  Closing waits for in-flight evaluations, which PolicyManager's swap relies on.
    """

    def __init__(self, backend_factory, *, workers: int, max_queue_depth: int, eval_timeout_ms: int,
                 on_close=None):
        if workers < 1:
            raise ValueError("workers must be >= 1")
        if max_queue_depth < 1:
            raise ValueError("max_queue_depth must be >= 1 (queue.Queue(0) would be unbounded)")
        if eval_timeout_ms <= 0:
            raise ValueError("eval_timeout_ms must be > 0")
        self._factory = backend_factory
        self._on_close = on_close
        self._cleanup_lock = threading.Lock()
        self._cleaned_up = False
        self._max_queue_depth = max_queue_depth
        self._eval_timeout_ms = eval_timeout_ms
        self._eval_timeout_s = eval_timeout_ms / 1000.0
        self._last_eval = 0.0                # duration of the latest healthy evaluation
        self._queue: "queue.Queue[Optional[_PoolItem]]" = queue.Queue(maxsize=max_queue_depth)
        self._closed = False
        self._state_lock = threading.Lock()
        self._close_lock = threading.Lock()
        self._backends: list = []
        self._threads: list = []
        try:
            for _ in range(workers):                         # fail construction if a backend cannot start
                self._backends.append(self._new_backend())
            for index in range(workers):
                thread = threading.Thread(target=self._worker, args=(index,),
                                          name=f"yog-engine-{index}", daemon=True)
                thread.start()
                self._threads.append(thread)
        except BaseException:
            # Stop already-started workers via sentinels (each closes its own backend), then close
            # backends whose worker never started, and release the snapshot callback.
            try:
                self.close()
            except Exception:
                pass
            for backend in self._backends[len(self._threads):]:
                try:
                    backend.close()
                except Exception:
                    pass
            self._run_on_close()
            raise

    def _new_backend(self):
        return self._factory()

    def _run_on_close(self) -> None:
        with self._cleanup_lock:
            if self._cleaned_up:
                return
            self._cleaned_up = True
            callback = self._on_close
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    @staticmethod
    def _force_kill(backend) -> None:
        if backend is None:
            return
        killer = getattr(backend, "kill_now", None)
        if killer is not None:
            try:
                killer()
            except Exception:
                pass

    def _expire(self, backend, fired: threading.Event) -> None:
        fired.set()
        self._force_kill(backend)

    def check(self, request: dict) -> dict:
        item = _PoolItem(request=request, done=threading.Event(), cancelled=False)
        with self._state_lock:
            if self._closed:
                raise EngineError("the engine is closed")
            try:
                self._queue.put_nowait(item)
            except queue.Full:
                raise EngineOverloadError(
                    f"EVAL_OVERLOAD: queue is full (max_queue_depth={self._max_queue_depth})") from None
        if item.done.wait(timeout=self._eval_timeout_s):
            if item.exc is not None:
                raise item.exc
            return item.result
        # Completion and cancellation meet under item.lock: if the worker already published its
        # result, use it; otherwise mark the item cancelled and kill exactly the backend that owns
        # it.  The worker re-checks the same cancellation flag before publishing completion, so a
        # backend killed here is always retired and replaced by the worker.
        with item.lock:
            if item.done.is_set():
                if item.exc is not None:
                    raise item.exc
                return item.result
            item.cancelled = True
        # Only this caller's budget ran out.  A healthy evaluation is left to finish; the worker's
        # watchdog kills the backend only if the evaluation itself overruns.
        raise EngineTimeoutError(f"EVAL_TIMEOUT: evaluation exceeded {self._eval_timeout_ms} ms")

    def _worker(self, index: int) -> None:
        backend = self._backends[index]
        while True:
            item = self._queue.get()
            if item is None:                                   # sentinel: closing
                if backend is not None:
                    try:
                        backend.close()
                    except Exception:
                        pass
                return
            # Shed a request that can no longer finish in time.  The 0.8 cap means a fresh request
            # always runs, so one slow evaluation cannot make the pool refuse forever.
            expected = min(self._last_eval, 0.8 * self._eval_timeout_s)
            if time.monotonic() - item.enqueued + expected >= self._eval_timeout_s:
                with item.lock:
                    item.exc = EngineTimeoutError("EVAL_TIMEOUT: no time left after queue wait")
                    item.done.set()
                continue
            with item.lock:
                if item.cancelled:                             # caller gave up before we started
                    continue                                   # backend untouched
                item.backend = backend
            result = None
            error = None
            cancelled = False
            fired = threading.Event()
            try:
                if backend is None:
                    # A previous replacement failed: retry the factory for the next item instead of
                    # killing this worker or draining other workers' queue entries.
                    backend = self._backends[index] = self._new_backend()
                    with item.lock:
                        if item.cancelled:
                            cancelled = True
                        else:
                            item.backend = backend
                    if cancelled:
                        continue                               # keep the fresh backend for the next item
                # The grace lets the caller's own deadline (and the backend's timeout) act first.
                watchdog = threading.Timer(self._eval_timeout_s + 0.05, self._expire, args=(backend, fired))
                watchdog.daemon = True
                watchdog.start()
                began = time.monotonic()
                try:
                    result = backend.check(item.request)
                finally:
                    watchdog.cancel()
                    watchdog.join()
                if not fired.is_set():
                    self._last_eval = time.monotonic() - began
            except BaseException as exc:                       # EngineError and anything unforeseen
                error = exc
            with item.lock:
                if not item.cancelled:
                    item.result = result
                    item.exc = error
                    item.done.set()
            if fired.is_set():
                # The watchdog killed this backend, so replace it.  Only this thread touches it.
                if backend is not None:
                    try:
                        backend.close()
                    except Exception:
                        pass
                try:
                    backend = self._backends[index] = self._new_backend()
                except Exception:
                    backend = self._backends[index] = None
                item.done.set()

    def close(self) -> None:
        with self._close_lock:
            try:
                with self._state_lock:
                    if self._closed:
                        return
                    self._closed = True
                    pending = []
                    while True:
                        try:
                            queued = self._queue.get_nowait()
                        except queue.Empty:
                            break
                        if queued is not None:
                            pending.append(queued)
                for item in pending:
                    with item.lock:
                        if not item.cancelled and not item.done.is_set():
                            item.exc = EngineError("the engine is closed")
                            item.done.set()

                grace = self._eval_timeout_s + 5.0
                send_deadline = time.monotonic() + grace
                sent = 0
                while sent < len(self._threads):
                    remaining = send_deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        self._queue.put(None, timeout=min(0.1, remaining))
                        sent += 1
                    except queue.Full:
                        continue
                drain_deadline = time.monotonic() + grace
                for thread in self._threads:
                    remaining = drain_deadline - time.monotonic()
                    if remaining > 0:
                        thread.join(timeout=remaining)
                if any(thread.is_alive() for thread in self._threads):
                    # Any worker still stuck is inside a backend call that ignored its own timeout
                    # (e.g. a blocked stdin write, which has no timeout).  Force-unblock it: killing the
                    # subprocess makes the blocked write/read fail.  LibraryEngine has no kill_now: a
                    # stuck ctypes call is bounded by the engine's own max_millis budget.
                    for backend in self._backends:
                        self._force_kill(backend)
                    resend_deadline = time.monotonic() + 10.0
                    while any(thread.is_alive() for thread in self._threads) and time.monotonic() < resend_deadline:
                        try:
                            self._queue.put(None, timeout=0.1)
                        except queue.Full:
                            pass
                        for thread in self._threads:
                            if thread.is_alive():
                                thread.join(timeout=0.01)
                    final_deadline = time.monotonic() + 10.0
                    for thread in self._threads:
                        remaining = final_deadline - time.monotonic()
                        if remaining > 0:
                            thread.join(timeout=remaining)
            finally:
                self._run_on_close()


def make_engine(policy_text: str, work_dir: str, *, yogc_path: Optional[str] = None, prefer: str = "yogc",
                timeout: float = 5.0, workers: Optional[int] = None, max_queue_depth: int = 64,
                eval_timeout_ms: Optional[int] = None):
    """Builds an engine for ``policy_text``.  ``prefer`` is ``"yogc"`` or ``"library"``."""
    if workers is None:
        workers = min(4, os.cpu_count() or 1)
    if workers < 1:
        raise ValueError("workers must be >= 1")
    if max_queue_depth < 1:
        raise ValueError("max_queue_depth must be >= 1 (queue.Queue(0) would be unbounded)")
    if eval_timeout_ms is None:
        if timeout <= 0:
            raise ValueError("timeout must be > 0")
        eval_timeout_ms = max(1, int(round(timeout * 1000)))
    if eval_timeout_ms <= 0:
        raise ValueError("eval_timeout_ms must be > 0")
    cleanup = None
    if prefer == "library":
        factory = lambda: LibraryEngine(policy_text, eval_timeout_ms=eval_timeout_ms)
    else:
        if not yogc_path:
            raise EngineError("no yogc executable configured")
        os.makedirs(work_dir, exist_ok=True)
        # Each snapshot gets a fresh immutable file.  Never overwrite or reuse a path: a crashed or
        # timed-out old backend may restart from its path, and must not pick up a newer policy.
        fd, path = tempfile.mkstemp(prefix="policy-", suffix=".yog", dir=work_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(policy_text)
        except BaseException:
            try:
                os.unlink(path)
            except OSError:
                pass
            raise

        def cleanup(snapshot_path=path) -> None:
            try:
                os.unlink(snapshot_path)
            except OSError:
                pass

        factory = lambda: YogcEngine(yogc_path, path, timeout=eval_timeout_ms / 1000.0)
    # Always return a PooledEngine so workers=1 keeps the same deadline/backpressure/close contract.
    try:
        return PooledEngine(factory, workers=workers, max_queue_depth=max_queue_depth,
                            eval_timeout_ms=eval_timeout_ms, on_close=cleanup)
    except BaseException:
        if cleanup is not None:
            cleanup()
        raise
