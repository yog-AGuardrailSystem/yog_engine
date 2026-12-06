"""Determinism and replay: the same request must produce the same decision.

The claim in the README is that decisions are deterministic and replayable.  This
module exercises it against the real C engine: the same request is evaluated 200
times on one engine, then once on each of five fresh engine processes.  Every run
must agree on the decision, the reason, and the names of the obligations.

Skipped when no usable ``yogc`` exists.  Set ``YOGC`` to a path, or build
``yog/build*/yogc``.  CI builds it.
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys
from pathlib import Path

import pytest

from yog_platform.engine import YogcEngine
from yog_platform.gateway import Gateway

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / "examples" / "ai_guardrails" / "v2_gateway.yog"

sys.path.insert(0, str(Path(__file__).parent))
from test_gateway import TOOLS  # noqa: E402


def find_yogc():
    candidates = [os.environ.get("YOGC")] + sorted(
        glob.glob(str(ROOT / "yog" / "build*" / ("yogc.exe" if os.name == "nt" else "yogc")))
    )
    for path in candidates:
        if not path or not Path(path).exists():
            continue
        try:
            if subprocess.run([path, "--version"], capture_output=True, timeout=20).returncode == 0:
                return path
        except (OSError, subprocess.SubprocessError):
            continue
    return None


YOGC = find_yogc()
pytestmark = pytest.mark.skipif(YOGC is None, reason="no usable yogc executable (build yog/ or set YOGC)")


def _request(path: str) -> dict:
    gateway = Gateway(
        None,
        tools=TOOLS,
        env={"stage": "dev"},
        state_provider=lambda: {"version": 1, "values": {"deletes_last_10m": 0}},
        clock=lambda: 1_700_000_000,
    )
    return gateway.build_request("agent-1", "read_file", {"path": path})


def _key(result: dict) -> tuple:
    return (
        result.get("decision"),
        result.get("reason"),
        tuple(obligation["name"] for obligation in result.get("obligations", [])),
    )


@pytest.mark.parametrize("path", ["/workspace/notes.txt", "/etc/passwd"])
def test_same_request_same_decision_200_times(path):
    engine = YogcEngine(YOGC, str(POLICY_PATH))
    try:
        request = _request(path)
        keys = {_key(engine.check(request)) for _ in range(200)}
    finally:
        engine.close()
    assert len(keys) == 1, f"decision changed between runs: {keys}"


@pytest.mark.parametrize("path", ["/workspace/notes.txt", "/etc/passwd"])
def test_same_request_same_decision_across_engine_restarts(path):
    request = _request(path)
    baseline = None
    for _ in range(5):
        engine = YogcEngine(YOGC, str(POLICY_PATH))
        try:
            current = _key(engine.check(request))
        finally:
            engine.close()
        if baseline is None:
            baseline = current
        else:
            assert current == baseline, f"decision changed after restart: {current} != {baseline}"


def test_allow_and_deny_are_not_vacuous():
    """Guard against the replay tests passing because every decision is the same DENY."""
    allow = YogcEngine(YOGC, str(POLICY_PATH))
    try:
        assert _key(allow.check(_request("/workspace/notes.txt")))[0] == "ALLOW"
        assert _key(allow.check(_request("/etc/passwd")))[0] == "DENY"
    finally:
        allow.close()
