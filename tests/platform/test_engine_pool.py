"""Concurrency, backpressure and fail-closed timeout tests for the engine worker pool."""
from __future__ import annotations

import concurrent.futures
import json
import sys
import threading
import time
from pathlib import Path

import pytest

from yog_platform import bundle, ed25519, engine as engine_mod
from yog_platform.engine import EngineError, YogcEngine, make_engine
from yog_platform.pdp import ReferencePDP
from yog_platform.policy import PolicyManager

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
FAKE = [sys.executable, str(HERE / "fake_yogc.py")]
SECRET = bytes(range(32))
KEYS = {"k1": ed25519.public_key(SECRET)}
NOT_AFTER = "2099-01-01T00:00:00Z"

REQ = {"actor": "agent-1", "action": "run_tool", "resource": "ok_tool"}


def _load_support():
    integration_dir = str(ROOT / "tests" / "integration")
    if integration_dir not in sys.path:
        sys.path.insert(0, integration_dir)
    import _support
    return _support


def _expected_fake(request: dict) -> dict:
    resource = request.get("resource", "")
    decision = "ALLOW" if resource.startswith("ok") else (
        "REQUIRE_APPROVAL" if resource == "deploy" else "DENY")
    return {
        "decision": decision,
        "reason": "fake",
        "matched_line": 1,
        "policy_version": 2,
        "obligations": [{"name": "audit", "args": [resource]}] if decision == "ALLOW" else [],
    }


class _SignallingBackend:
    """Signals when a fake yogc backend begins a check, then delegates to it."""

    def __init__(self, inner, started: threading.Event):
        self._inner = inner
        self._started = started

    def check(self, request: dict) -> dict:
        self._started.set()
        return self._inner.check(request)

    def close(self) -> None:
        self._inner.close()

    def kill_now(self) -> None:
        killer = getattr(self._inner, "kill_now", None)
        if killer is not None:
            killer()


def _hang_pool(tmp_path: Path, *, backend_timeout: float, eval_timeout_ms: int,
               max_queue_depth: int = 1):
    started = threading.Event()
    backends = []

    def factory():
        wrapper = _SignallingBackend(
            YogcEngine(FAKE + ["hang"], str(tmp_path / "policy.yog"), timeout=backend_timeout),
            started,
        )
        backends.append(wrapper)
        return wrapper

    pool = engine_mod.PooledEngine(
        factory, workers=1, max_queue_depth=max_queue_depth, eval_timeout_ms=eval_timeout_ms)
    return pool, started, backends


class _EchoBackend:
    """In-memory backend whose answer identifies the request (or a deliberately stale one)."""

    def __init__(self, *, started=None, release=None, stale_reason=None):
        self.started = started
        self.release = release
        self.stale_reason = stale_reason
        self.closed = False

    def check(self, request: dict) -> dict:
        if self.started is not None:
            self.started.set()
        if self.release is not None:
            assert self.release.wait(5.0), "test did not release the blocked backend"
        resource = request.get("resource", "")
        if self.stale_reason is not None:
            return {"decision": "ALLOW", "reason": self.stale_reason, "matched_line": 1,
                    "policy_version": 1, "obligations": []}
        decision = "ALLOW" if resource.startswith("ok") else (
            "REQUIRE_APPROVAL" if resource == "deploy" else "DENY")
        return {"decision": decision, "reason": f"echo:{resource}", "matched_line": 1,
                "policy_version": 1, "obligations": []}

    def close(self) -> None:
        self.closed = True

    def kill_now(self) -> None:
        if self.release is not None:
            self.release.set()


def test_pool_overload_fail_closed(tmp_path):
    pool, started, _ = _hang_pool(tmp_path, backend_timeout=0.5, eval_timeout_ms=10_000)
    errors = []

    def run_check(request):
        try:
            pool.check(request)
        except BaseException as exc:  # the blocked starters may fail on cleanup
            errors.append(exc)

    first = threading.Thread(target=run_check, args=(dict(REQ, resource="ok_first"),), daemon=True)
    second = threading.Thread(target=run_check, args=(dict(REQ, resource="ok_second"),), daemon=True)
    first.start()
    try:
        assert started.wait(2.0), "worker never picked up the first request"
        second.start()
        deadline = time.monotonic() + 2.0
        while pool._queue.qsize() < 1 and time.monotonic() < deadline:
            time.sleep(0.005)
        assert pool._queue.qsize() == 1, "second request did not fill the bounded queue"
        with pytest.raises(engine_mod.EngineOverloadError, match="EVAL_OVERLOAD") as excinfo:
            pool.check(dict(REQ, resource="ok_third"))
        assert isinstance(excinfo.value, EngineError)
    finally:
        pool.close()
        first.join(timeout=2.0)
        second.join(timeout=2.0)


def test_pool_timeout_fail_closed(tmp_path):
    pool, started, _ = _hang_pool(tmp_path, backend_timeout=0.5, eval_timeout_ms=300)
    try:
        began = time.perf_counter()
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT") as excinfo:
            pool.check(REQ)
        elapsed = time.perf_counter() - began
        assert isinstance(excinfo.value, EngineError)
        assert elapsed < 2.0, f"timeout took {elapsed:.3f}s"
        assert started.is_set()
    finally:
        pool.close()


def test_pool_timeout_force_kills_stuck_backend_and_recovers(tmp_path):
    created = []
    replaced = threading.Event()

    def factory():
        index = len(created)
        mode = "stall_before_read" if index == 0 else "ok"
        backend = YogcEngine(FAKE + [mode], str(tmp_path / "policy.yog"), timeout=5)
        created.append(backend)
        if index > 0:
            replaced.set()
        return backend

    pool = engine_mod.PooledEngine(
        factory, workers=1, max_queue_depth=2, eval_timeout_ms=1000)
    try:
        big_request = dict(REQ, resource="ok_" + ("x" * 200_000))
        began = time.perf_counter()
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT"):
            pool.check(big_request)
        assert time.perf_counter() - began < 2.0
        assert replaced.wait(2.0), "timed-out stuck backend was not retired and replaced"
        result = pool.check(dict(REQ, resource="ok_after_timeout"))
        assert result["decision"] == "ALLOW"
    finally:
        close_started = time.perf_counter()
        pool.close()
        assert time.perf_counter() - close_started < 2.0


def test_pool_worker_retries_failed_replacement_without_poisoning():
    started, release = threading.Event(), threading.Event()
    attempts = []

    class _Blocking:
        def __init__(self, index):
            self.index = index

        def check(self, request):
            if self.index == 0:
                started.set()
                release.wait(5.0)
            return {"decision": "ALLOW", "reason": f"backend:{self.index}", "matched_line": 1,
                    "policy_version": 1, "obligations": []}

        def close(self):
            pass

        def kill_now(self):
            release.set()

    def factory():
        index = len(attempts)
        attempts.append(index)
        if index == 1:
            raise EngineError("transient factory failure")
        return _Blocking(index)

    pool = engine_mod.PooledEngine(
        factory, workers=1, max_queue_depth=2, eval_timeout_ms=200)
    try:
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT"):
            pool.check(REQ)
        result = pool.check(dict(REQ, resource="ok_next"))
        assert result["decision"] == "ALLOW" and result["reason"] == "backend:2"
        assert started.is_set()
    finally:
        release.set()
        pool.close()


def test_make_engine_uses_unique_immutable_policy_files(tmp_path):
    # The same policy object must still get a fresh file: a crashed or timed-out backend may
    # restart from its snapshot path, so a later snapshot must never overwrite it.
    policy_text = "fact a(1)\n"
    first = make_engine(policy_text, str(tmp_path), yogc_path=FAKE + ["ok"], workers=1)
    first_path = Path(first._backends[0]._policy)
    second = make_engine(policy_text, str(tmp_path), yogc_path=FAKE + ["ok"], workers=1)
    second_path = Path(second._backends[0]._policy)
    try:
        assert first_path != second_path
        assert first_path.read_text(encoding="utf-8") == policy_text
        assert second_path.read_text(encoding="utf-8") == policy_text
    finally:
        first.close()
        second.close()
    assert not first_path.exists()
    assert not second_path.exists()


def test_make_engine_removes_policy_snapshot_when_construction_fails(tmp_path):
    work = tmp_path / "work"
    with pytest.raises(EngineError):
        make_engine("fact a(1)\n", str(work), yogc_path=FAKE + ["bad_compile"], workers=1)
    assert list(work.glob("policy-*.yog")) == []


def test_make_engine_library_sets_native_timeout_budget_and_translates_timeout(tmp_path, monkeypatch):
    created = []

    class _FakeEvaluationError(RuntimeError):
        pass

    class _FakeYog:
        def __init__(self, text):
            self.text = text
            self.resource_limits = {"max_millis": 10_000}
            self.closed = False
            created.append(self)

        def check_json(self, request):
            raise _FakeEvaluationError("evaluation time limit exceeded (250 ms)")

        def close(self):
            self.closed = True

    class _FakeModule:
        Yog = _FakeYog
        YogEvaluationError = _FakeEvaluationError

    monkeypatch.setitem(sys.modules, "yog", _FakeModule)
    engine = make_engine("fact a(1)\n", str(tmp_path), prefer="library", workers=1,
                         eval_timeout_ms=250)
    try:
        assert created and created[0].resource_limits["max_millis"] == 250
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT"):
            engine.check(REQ)
    finally:
        engine.close()
    assert created[0].closed


def test_make_engine_honors_legacy_timeout_keyword(tmp_path):
    engine = make_engine("", str(tmp_path), yogc_path=FAKE + ["hang"], workers=1, timeout=0.2)
    try:
        began = time.perf_counter()
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT"):
            engine.check(REQ)
        assert time.perf_counter() - began < 1.5
    finally:
        engine.close()


def test_pool_cancelled_item_does_not_corrupt_next_result():
    started, release = threading.Event(), threading.Event()
    replaced = threading.Event()
    created = []

    class _Hanging(_EchoBackend):
        def kill_now(self):
            release.set()

    def factory():
        index = len(created)
        backend = _Hanging(
            started=started if index == 0 else None,
            release=release if index == 0 else None,
            stale_reason="stale:first" if index == 0 else None,
        )
        created.append(backend)
        if index > 0:
            replaced.set()
        return backend

    pool = engine_mod.PooledEngine(factory, workers=1, max_queue_depth=2, eval_timeout_ms=300)
    try:
        with pytest.raises(engine_mod.EngineTimeoutError, match="EVAL_TIMEOUT"):
            pool.check(dict(REQ, resource="ok_first"))
        assert started.is_set()
        assert replaced.wait(2.0), "hung backend was not retired and replaced"
        result = pool.check(dict(REQ, resource="ok_second"))
        assert result["decision"] == "ALLOW"
        assert result["reason"] == "echo:ok_second"
        assert created[0].closed
    finally:
        release.set()
        pool.close()


def test_pool_completion_at_deadline_does_not_poison_worker(monkeypatch):
    """A worker finishing right at the deadline must not keep a backend killed by the timeout."""
    import types
    real_threading = engine_mod.threading

    class _SlowSetEvent(real_threading.Event):
        slow_next = True

        def set(self):
            if type(self).slow_next:
                type(self).slow_next = False
                time.sleep(0.5)
            super().set()

    monkeypatch.setattr(engine_mod, "threading", types.SimpleNamespace(
        Event=_SlowSetEvent, Lock=real_threading.Lock, Thread=real_threading.Thread,
        Timer=real_threading.Timer))
    created = []

    class _Backend:
        def __init__(self):
            self.closed = False

        def check(self, request):
            if self.closed:
                raise EngineError("the engine is closed")
            return {"decision": "ALLOW", "reason": f"echo:{request.get('resource')}",
                    "matched_line": 1, "policy_version": 1, "obligations": []}

        def close(self):
            self.closed = True

        def kill_now(self):
            self.closed = True

    def factory():
        backend = _Backend()
        created.append(backend)
        return backend

    pool = engine_mod.PooledEngine(
        factory, workers=1, max_queue_depth=2, eval_timeout_ms=50)
    try:
        try:
            first = pool.check(dict(REQ, resource="ok_first"))
        except engine_mod.EngineTimeoutError:
            first = None
        if first is not None:
            assert first["reason"] == "echo:ok_first"
        result = pool.check(dict(REQ, resource="ok_second"))
        assert result["reason"] == "echo:ok_second"
        assert not created[-1].closed
    finally:
        pool.close()


def test_pool_results_match_and_are_deterministic(tmp_path):
    requests = [
        {"actor": "a", "action": "run_tool", "resource": "ok_1"},
        {"actor": "a", "action": "run_tool", "resource": "deploy"},
        {"actor": "a", "action": "run_tool", "resource": "other_1"},
        {"actor": "a", "action": "run_tool", "resource": "ok_2", "args": {"x": 1}},
        {"actor": "a", "action": "run_tool", "resource": "deploy", "args": {"x": 2}},
        {"actor": "a", "action": "run_tool", "resource": "no_3"},
        {"actor": "a", "action": "run_tool", "resource": "ok_3"},
        {"actor": "a", "action": "run_tool", "resource": "deploy"},
    ]
    expected = [_expected_fake(request) for request in requests]
    pooled = make_engine("", str(tmp_path / "pool"), yogc_path=FAKE + ["ok"], workers=3,
                         max_queue_depth=8, eval_timeout_ms=5000)
    single = make_engine("", str(tmp_path / "single"), yogc_path=FAKE + ["ok"], workers=1)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            got_pooled = list(executor.map(pooled.check, requests))
        got_single = [single.check(request) for request in requests]
    finally:
        pooled.close()
        single.close()
    assert got_pooled == expected
    assert got_single == expected
    dumped = lambda rows: [json.dumps(row, sort_keys=True, separators=(",", ":")) for row in rows]
    assert dumped(got_pooled) == dumped(got_single)


def test_pool_worker_recovers_after_backend_crash(tmp_path):
    pool = engine_mod.PooledEngine(
        lambda: YogcEngine(FAKE + ["crash_after_one"], str(tmp_path / "policy.yog"), timeout=3),
        workers=1, max_queue_depth=2, eval_timeout_ms=5000,
    )
    try:
        assert pool.check(REQ)["decision"] == "ALLOW"
        with pytest.raises(EngineError):
            pool.check(dict(REQ, resource="ok_second"))
        assert pool.check(dict(REQ, resource="ok_third"))["decision"] == "ALLOW"
    finally:
        pool.close()


def test_pool_close_drains_in_flight_and_rejects_new():
    started = threading.Event()
    closed = []

    class _SlowBackend:
        def check(self, request: dict) -> dict:
            started.set()
            time.sleep(0.3)
            return {"decision": "ALLOW", "reason": f"slow:{request.get('resource')}",
                    "matched_line": 1, "policy_version": 1, "obligations": []}

        def close(self) -> None:
            closed.append(self)

    pool = engine_mod.PooledEngine(
        lambda: _SlowBackend(), workers=1, max_queue_depth=2, eval_timeout_ms=5000)
    outcome = {}
    worker = threading.Thread(target=lambda: outcome.setdefault("result", pool.check(REQ)), daemon=True)
    worker.start()
    try:
        assert started.wait(2.0), "slow backend never started"
        pool.close()
        worker.join(timeout=2.0)
        assert not worker.is_alive()
        assert outcome["result"]["decision"] == "ALLOW"
        assert outcome["result"]["reason"] == "slow:ok_tool"
        assert closed
        with pytest.raises(EngineError, match="closed"):
            pool.check(REQ)
    finally:
        pool.close()


def test_pool_close_is_idempotent():
    closed = []

    class _ClosingBackend:
        def check(self, request: dict) -> dict:
            return {"decision": "ALLOW", "reason": "ok", "matched_line": 1,
                    "policy_version": 1, "obligations": []}

        def close(self) -> None:
            closed.append(self)

    pool = engine_mod.PooledEngine(
        lambda: _ClosingBackend(), workers=2, max_queue_depth=2, eval_timeout_ms=1000)
    pool.close()
    pool.close()
    assert len(closed) == 2


def test_pool_concurrent_close_waits_for_the_first_drain():
    started, release = threading.Event(), threading.Event()
    closed = []

    class _BlockingBackend:
        def check(self, request: dict) -> dict:
            started.set()
            assert release.wait(5.0), "test did not release the blocked backend"
            return {"decision": "ALLOW", "reason": "ok", "matched_line": 1,
                    "policy_version": 1, "obligations": []}

        def close(self) -> None:
            closed.append(self)

    pool = engine_mod.PooledEngine(
        lambda: _BlockingBackend(), workers=1, max_queue_depth=1, eval_timeout_ms=5000)
    outcome = {}
    worker = threading.Thread(target=lambda: outcome.setdefault("result", pool.check(REQ)), daemon=True)
    worker.start()
    assert started.wait(2.0)
    first_close = threading.Thread(target=pool.close, daemon=True)
    second_close = threading.Thread(target=pool.close, daemon=True)
    first_close.start()
    time.sleep(0.05)
    second_close.start()
    try:
        time.sleep(0.1)
        assert second_close.is_alive(), "a concurrent close returned before the drain finished"
        release.set()
        first_close.join(timeout=2.0)
        second_close.join(timeout=2.0)
        worker.join(timeout=2.0)
        assert not first_close.is_alive() and not second_close.is_alive()
        assert not worker.is_alive()
        assert outcome["result"]["decision"] == "ALLOW"
        assert closed
    finally:
        release.set()
        pool.close()


def test_pool_constructor_cleans_up_when_thread_start_fails(monkeypatch):
    import types
    created, closed, cleanup = [], [], []

    class _Backend:
        def check(self, request):
            return {"decision": "ALLOW", "reason": "ok", "matched_line": 1,
                    "policy_version": 1, "obligations": []}

        def close(self):
            closed.append(self)

    def factory():
        backend = _Backend()
        created.append(backend)
        return backend

    real_threading = engine_mod.threading
    calls = {"n": 0}

    class _FailingThread(real_threading.Thread):
        def start(self):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("can't start new thread")
            return super().start()

    monkeypatch.setattr(engine_mod, "threading", types.SimpleNamespace(
        Thread=_FailingThread, Event=real_threading.Event, Lock=real_threading.Lock))
    with pytest.raises(RuntimeError, match="new thread"):
        engine_mod.PooledEngine(
            factory, workers=3, max_queue_depth=1, eval_timeout_ms=100,
            on_close=lambda: cleanup.append(1))
    deadline = time.monotonic() + 2.0
    while (any(t.name.startswith("yog-engine-") and t.is_alive() for t in threading.enumerate())
           and time.monotonic() < deadline):
        time.sleep(0.01)
    assert not any(t.name.startswith("yog-engine-") and t.is_alive() for t in threading.enumerate())
    assert len(created) == 3
    assert len(closed) == 3
    assert cleanup == [1]


@pytest.mark.parametrize("kwargs", [
    {"workers": 0, "max_queue_depth": 1, "eval_timeout_ms": 1000},
    {"workers": 1, "max_queue_depth": 0, "eval_timeout_ms": 1000},
    {"workers": 1, "max_queue_depth": 1, "eval_timeout_ms": 0},
])
def test_pool_bad_config_rejected_at_construction(kwargs):
    called = []

    def factory():
        called.append(True)
        return _EchoBackend()

    with pytest.raises(ValueError):
        engine_mod.PooledEngine(factory, **kwargs)
    assert called == []


POLICY_V1 = (
    'version 2\n'
    'allow run_tool(A, "ok-a"):\n'
    '    A == "team-a"\n'
)
POLICY_V2 = POLICY_V1 + (
    'allow run_tool(A, "ok-b"):\n'
    '    A == "team-a"\n'
)


def _bundle_doc(version: int, text: str) -> dict:
    return bundle.build_bundle(
        {"main.yog": text}, policy_version=version, key_id="k1", secret=SECRET,
        created="2026-01-01T00:00:00Z", not_after=NOT_AFTER)


def test_reload_during_concurrent_eval_is_consistent():
    manager = PolicyManager(ReferencePDP, KEYS)
    manager.load_bundle(_bundle_doc(1, POLICY_V1))
    requests = [
        {"actor": "team-a", "action": "run_tool", "resource": "ok-a"},
        {"actor": "team-a", "action": "run_tool", "resource": "ok-b"},
        {"actor": "team-a", "action": "run_tool", "resource": "ok-c"},
        {"actor": "team-b", "action": "run_tool", "resource": "ok-a"},
    ]
    allowed_decisions = {
        ("team-a", "ok-a"): {"ALLOW"},
        ("team-a", "ok-b"): {"DENY", "ALLOW"},
        ("team-a", "ok-c"): {"DENY"},
        ("team-b", "ok-a"): {"DENY"},
    }
    stop = threading.Event()
    failures = []

    def evaluate():
        while not stop.is_set():
            for request in requests:
                loaded = manager.acquire_current()
                if loaded is None:
                    continue
                try:
                    result = loaded.engine.check(request)
                except BaseException as exc:
                    failures.append(("exception", type(exc).__name__, str(exc), request))
                    continue
                finally:
                    manager.release(loaded)
                decision = result.get("decision")
                key = (request["actor"], request["resource"])
                if decision not in allowed_decisions[key]:
                    failures.append(("unexpected", decision, request))
                if decision == "ALLOW" and key not in {("team-a", "ok-a"), ("team-a", "ok-b")}:
                    failures.append(("allow-not-permitted", decision, request))

    threads = [threading.Thread(target=evaluate, daemon=True) for _ in range(4)]
    for thread in threads:
        thread.start()
    try:
        for version in range(2, 14):
            text = POLICY_V1 if version % 2 == 0 else POLICY_V2
            manager.load_bundle(_bundle_doc(version, text))
    finally:
        stop.set()
        for thread in threads:
            thread.join(timeout=5.0)
        manager.close()
    assert not failures, failures[:5]


def test_real_pool_matches_reference(tmp_path):
    _support = _load_support()
    yogc = _support.require_yogc()
    policy_text = (ROOT / "examples" / "ai_guardrails" / "v2_gateway.yog").read_text(encoding="utf-8")
    reference = ReferencePDP(policy_text)
    pool = make_engine(policy_text, str(tmp_path / "work"), yogc_path=yogc, workers=4,
                       max_queue_depth=16, eval_timeout_ms=5000)
    requests = [
        {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
         "args": {"input": {"path": "/workspace/notes.txt"}}},
        {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
         "args": {"input": {"path": "/etc/passwd"}}},
        {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
         "args": {"input": {"path": "/workspace/x"}}, "env": {"stage": "prod"}},
        {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
         "args": {"input": {"path": "/workspace/x"}},
         "state": {"version": 1, "values": {"deletes_last_10m": 3}}},
        {"actor": "agent-1", "action": "run_tool", "resource": "unknown_tool", "args": {}},
    ]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            got = list(executor.map(pool.check, requests))
    finally:
        pool.close()
    for request, result in zip(requests, got):
        want = reference.check(request)
        assert result.get("decision") == want.get("decision"), (request, result, want)


class _Timed:
    def __init__(self, seconds):
        self.seconds, self.calls, self.killed = seconds, [], False

    def check(self, request):
        self.calls.append(request["resource"])
        time.sleep(self.seconds)
        return {"decision": "ALLOW", "reason": request["resource"], "obligations": []}

    def close(self):
        pass

    def kill_now(self):
        self.killed = True


def _burst(pool, count):
    def one(i):
        try:
            return pool.check(dict(REQ, resource=f"ok_{i}"))
        except EngineError as exc:
            return exc

    with concurrent.futures.ThreadPoolExecutor(count) as executor:
        return list(executor.map(one, range(count)))


def test_overload_does_not_retire_healthy_backends_or_run_stale_requests():
    created = []

    def factory():
        created.append(_Timed(0.3))
        return created[-1]

    pool = engine_mod.PooledEngine(factory, workers=1, max_queue_depth=8, eval_timeout_ms=500)
    try:
        results = _burst(pool, 5)
        assert sum(isinstance(r, dict) for r in results) >= 1
        time.sleep(0.6)
        assert len(created) == 1 and not created[0].killed
        assert len(created[0].calls) <= 2              # the rest had no time left and were not run
        assert pool.check(dict(REQ, resource="ok_after"))["reason"] == "ok_after"
    finally:
        pool.close()
