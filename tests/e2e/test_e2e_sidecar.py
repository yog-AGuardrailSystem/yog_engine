"""End-to-end (L7) test skeleton for yog_platform sidecar.

Starts a real ``python -m yog_platform serve`` subprocess, sends HTTP requests
to ``/healthz`` and ``/v1/check``, and verifies ALLOW, DENY, REQUIRE_APPROVAL
decisions as well as the written audit log.
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_INTEGRATION_DIR = str(ROOT / "tests" / "integration")
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

E2E_POLICY = """version 2
input arg(text, any)

allow run_tool(A, "read_file"):
    arg("input.path", P)
    under(P, "/work")

require_approval run_tool(A, "deploy"):
    true == true
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with _NO_PROXY_OPENER.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


@pytest.fixture()
def sidecar_env(tmp_path: Path):
    """Build a signed bundle, start `yog_platform serve`, and yield (base_url, audit_path)."""
    key_dir = tmp_path / "keys"
    policy_dir = tmp_path / "policies"
    policy_dir.mkdir()
    (policy_dir / "main.yog").write_text(E2E_POLICY, encoding="utf-8", newline="\n")
    bundle_path = tmp_path / "bundle.yogb"
    audit_path = tmp_path / "audit.jsonl"

    subprocess.run(
        [sys.executable, "-m", "yog_platform", "bundle", "keygen", "--out", str(key_dir), "--key-id", "e2e-k1"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            sys.executable, "-m", "yog_platform", "bundle", "build",
            "--dir", str(policy_dir),
            "--version", "1",
            "--key", str(key_dir / "e2e-k1.secret"),
            "--key-id", "e2e-k1",
            "--out", str(bundle_path),
        ],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )

    if _INTEGRATION_DIR not in sys.path:
        sys.path.insert(0, _INTEGRATION_DIR)
    from _support import require_yogc

    yogc_bin = require_yogc()
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "yog_platform", "serve",
            "--bundle", str(bundle_path),
            "--pub", f"e2e-k1:{key_dir / 'e2e-k1.public'}",
            "--yogc", yogc_bin,
            "--audit", str(audit_path),
            "--host", "127.0.0.1",
            "--port", str(port),
                "--allow-insecure-localhost",
        ],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10.0
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                stdout, stderr = proc.communicate(timeout=5)
                pytest.fail(f"yog_platform serve exited early ({proc.returncode}):\n{stdout}\n{stderr}")
            try:
                status, _ = _http_json(f"{base_url}/healthz")
                if status == 200:
                    ready = True
                    break
            except (urllib.error.URLError, ConnectionError, OSError):
                time.sleep(0.1)

        if not ready:
            proc.kill()
            stdout, stderr = proc.communicate(timeout=5)
            pytest.fail(f"yog_platform serve did not become healthy:\n{stdout}\n{stderr}")

        yield base_url, audit_path
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate(timeout=5)
        else:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()


def test_e2e_decisions_and_audit(sidecar_env):
    """Verify ALLOW, DENY, REQUIRE_APPROVAL decisions and audit log entries."""
    from yog_platform import audit

    base_url, audit_path = sidecar_env

    def check(resource: str, arguments: dict) -> tuple[int, dict]:
        return _http_json(
            f"{base_url}/v1/check",
            {
                "actor": "alice",
                "action": "run_tool",
                "resource": resource,
                "args": {"input": arguments},
                "env": {},
                "now": 1_700_000_000,
            },
        )

    # 1. ALLOW (inside /work)
    status, allow_body = check("read_file", {"path": "/work/ok_doc.txt"})
    assert status == 200, allow_body
    assert allow_body["decision"] == "ALLOW", allow_body

    # 2. DENY (outside /work)
    status, deny_body = check("read_file", {"path": "/etc/secret"})
    assert status == 200, deny_body
    assert deny_body["decision"] == "DENY", deny_body

    # 3. REQUIRE_APPROVAL
    status, approval_body = check("deploy", {})
    assert status == 200, approval_body
    assert approval_body["decision"] == "REQUIRE_APPROVAL", approval_body

    # 4. Audit log verification (content + hash-chain integrity)
    assert audit_path.exists(), "audit log file was not created"
    count, last_hash = audit.verify(str(audit_path))
    assert count == 3
    assert last_hash
    entries = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    decisions = [e.get("decision") for e in entries]
    assert decisions == ["ALLOW", "DENY", "REQUIRE_APPROVAL"]
