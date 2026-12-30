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
    __slots__ = ("request", "result", "exc", "done", "cancelled")

    def __init__(self, request, done: threading.Event, cancelled: bool):
        self.request = request
        self.result = None
        self.exc = None
        self.done = done
        # Written by the caller, read by the worker.  A torn bool is impossible in CPython and the
        # worker treats any observation of cancellation conservatively, so no lock is needed.
        self.cancelled = cancelled


class YogcEngine:
    def __init__(self, yogc_path, policy_path: str, *, timeout: float = 5.0):
        # `yogc_path` is the executable, or a command prefix such as [python, script] (used in tests).
        self._yogc = list(yogc_path) if isinstance(yogc_path, (list, tuple)) else [yogc_path]
        self._policy = policy_path
        self._timeout = timeout
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._lines: "queue.Queue[Optional[str]]" = queue.Queue()
        self._closed = False
        validate = subprocess.run([*self._yogc, "validate", policy_path], capture_output=True, text=True)
        if validate.returncode != 0:
            raise EngineError(f"the policy does not compile: {(validate.stderr or validate.stdout).strip()}")
        self._start()

    # -- process management ---------------------------------------------------
    def _start(self) -> None:
        self._lines = queue.Queue()
        proc = subprocess.Popen([*self._yogc, "batch-json", self._policy], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                encoding="utf-8", bufsize=1)
        self._proc = proc

        def pump(stream, sink):
            for line in stream:
                sink.put(line)
            sink.put(None)                          # end of stream: the process exited

        threading.Thread(target=pump, args=(proc.stdout, self._lines), daemon=True).start()

    def _kill(self) -> None:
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
            if self._proc is None or self._proc.poll() is not None:
                self._kill()
                self._start()                                  # recover from a crash on the next call
            try:
                assert self._proc is not None and self._proc.stdin is not None
                self._proc.stdin.write(line + "\n")
                self._proc.stdin.flush()
                reply = self._lines.get(timeout=self._timeout)
            except (OSError, ValueError, queue.Empty) as exc:
                self._kill()                                   # a hung or broken process is never reused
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
            self._closed = True
            self._kill()

    def kill_now(self) -> None:
        """Force-kill the subprocess without taking the request lock.

        Only for the pool's close path: a check blocked on a full pipe (a write has no timeout) must
        be unblocked from outside.  Killing is safe because ``check`` already treats a dead process
        as ``EngineError`` (``OSError`` on write, or the end-of-stream ``None`` on read).
        """
        proc = self._proc
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass


class LibraryEngine:
    """In-process engine using the ctypes binding (``bindings/python``)."""

    def __init__(self, policy_text: str):
        import yog                                              # the binding package, not the reference
        self._yog = yog
        self._policy = yog.Yog(policy_text)
        self._closed = False

    def check(self, request: dict) -> dict:
        if self._closed:
            raise EngineError("the engine is closed")
        try:
            outcome = self._policy.check_json(request)
        except self._yog.YogEvaluationError as exc:
            return {"error": {"message": str(exc), "line": 0, "column": 0}}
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

    def __init__(self, backend_factory, *, workers: int, max_queue_depth: int, eval_timeout_ms: int):
        if workers < 1:
            raise ValueError("workers must be >= 1")
        if max_queue_depth < 1:
            raise ValueError("max_queue_depth must be >= 1 (queue.Queue(0) would be unbounded)")
        if eval_timeout_ms <= 0:
            raise ValueError("eval_timeout_ms must be > 0")
        self._factory = backend_factory
        self._max_queue_depth = max_queue_depth
        self._eval_timeout_ms = eval_timeout_ms
        self._eval_timeout_s = eval_timeout_ms / 1000.0
        self._queue: "queue.Queue[Optional[_PoolItem]]" = queue.Queue(maxsize=max_queue_depth)
        self._closed = False
        self._state_lock = threading.Lock()
        self._dead: set[int] = set()
        self._backends: list = []
        try:
            for _ in range(workers):                         # fail construction if a backend cannot start
                self._backends.append(self._new_backend())
        except BaseException:
            for backend in self._backends:
                try:
                    backend.close()
                except Exception:
                    pass
            raise
        self._threads = []
        for index in range(workers):
            thread = threading.Thread(target=self._worker, args=(index,), name=f"yog-engine-{index}",
                                      daemon=True)
            self._threads.append(thread)
            thread.start()

    def _new_backend(self):
        return self._factory()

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
        if not item.done.wait(timeout=self._eval_timeout_s):
            item.cancelled = True
            raise EngineTimeoutError(f"EVAL_TIMEOUT: evaluation exceeded {self._eval_timeout_ms} ms")
        if item.exc is not None:
            raise item.exc
        return item.result

    def _worker(self, index: int) -> None:
        backend = self._backends[index]
        while True:
            item = self._queue.get()
            if item is None:                                   # sentinel: closing
                try:
                    backend.close()
                except Exception:
                    pass
                return
            if item.cancelled:                                 # caller gave up before we started
                continue                                       # backend untouched
            try:
                item.result = backend.check(item.request)
            except BaseException as exc:                       # EngineError and anything unforeseen
                item.exc = exc
            if item.cancelled:
                # The caller timed out while this backend ran.  The backend's pipes may hold a
                # late reply that the next request could misattribute (strict FIFO per process),
                # so retire the backend.  Only this thread touches it, so this is safe.
                try:
                    backend.close()
                except Exception:
                    pass
                try:
                    backend = self._backends[index] = self._new_backend()
                except Exception:
                    # Factory failure: this worker must not die silently while the pool looks
                    # healthy.  Fail every future item routed to it.
                    self._backends[index] = None
                    self._dead.add(index)
                    item.done.set()
                    self._poison_worker()
                    return
            item.done.set()

    def _poison_worker(self) -> None:
        while True:
            try:
                leftover = self._queue.get(timeout=0.5)
            except queue.Empty:
                if self._closed:
                    return
                continue
            if leftover is None:
                return
            if not leftover.done.is_set():
                leftover.exc = EngineError("engine worker failed and was not replaced")
                leftover.done.set()

    def close(self) -> None:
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
            if not item.done.is_set():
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
        for thread in self._threads:
            thread.join(timeout=grace)
        if any(thread.is_alive() for thread in self._threads):
            # Any worker still stuck is inside a backend call that ignored its own timeout (e.g. a
            # blocked stdin write, which has no timeout).  Force-unblock it: killing the subprocess
            # makes the blocked write/read fail.  LibraryEngine has no kill_now: a stuck ctypes call
            # is bounded by the engine's own max_millis budget.
            for backend in self._backends:
                if backend is not None:
                    killer = getattr(backend, "kill_now", None)
                    if killer is not None:
                        try:
                            killer()
                        except Exception:
                            pass
            resend_deadline = time.monotonic() + 10.0
            while any(thread.is_alive() for thread in self._threads) and time.monotonic() < resend_deadline:
                try:
                    self._queue.put(None, timeout=0.1)
                except queue.Full:
                    pass
                for thread in self._threads:
                    if thread.is_alive():
                        thread.join(timeout=0.01)
            for thread in self._threads:
                thread.join(timeout=10.0)


def make_engine(policy_text: str, work_dir: str, *, yogc_path: Optional[str] = None, prefer: str = "yogc",
                timeout: float = 5.0, workers: Optional[int] = None, max_queue_depth: int = 64,
                eval_timeout_ms: int = 5000):
    """Builds an engine for ``policy_text``.  ``prefer`` is ``"yogc"`` or ``"library"``."""
    if workers is None:
        workers = min(4, os.cpu_count() or 1)
    if workers < 1:
        raise ValueError("workers must be >= 1")
    if max_queue_depth < 1:
        raise ValueError("max_queue_depth must be >= 1 (queue.Queue(0) would be unbounded)")
    if eval_timeout_ms <= 0:
        raise ValueError("eval_timeout_ms must be > 0")
    if prefer == "library":
        factory = lambda: LibraryEngine(policy_text)
    else:
        if not yogc_path:
            raise EngineError("no yogc executable configured")
        os.makedirs(work_dir, exist_ok=True)
        path = os.path.join(work_dir, f"policy-{os.getpid()}-{threading.get_ident()}-{id(policy_text)}.yog")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(policy_text)
        # Pooled backends derive their per-request timeout from the pool deadline, not the legacy
        # `timeout` argument (which still applies to a directly constructed YogcEngine).
        factory = lambda: YogcEngine(yogc_path, path, timeout=eval_timeout_ms / 1000.0)
    # Always return a PooledEngine so workers=1 keeps the same deadline/backpressure/close contract.
    return PooledEngine(factory, workers=workers, max_queue_depth=max_queue_depth,
                        eval_timeout_ms=eval_timeout_ms)
