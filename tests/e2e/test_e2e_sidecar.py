"""End-to-end (L7) test skeleton for yog_platform sidecar.

Starts a real ``python -m yog_platform serve`` subprocess, sends HTTP requests
to ``/healthz`` and ``/v1/check``, and verifies ALLOW, DENY, REQUIRE_APPROVAL
decisions as well as the written audit log.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FAKE_YOGC = ROOT / "tests" / "platform" / "fake_yogc.py"


def _find_real_yogc() -> str | None:
    candidates = [
        os.environ.get("YOGC"),
        shutil.which("yogc"),
        *sorted(glob.glob(str(ROOT / "yog" / "build*" / ("yogc.exe" if os.name == "nt" else "yogc")))),
    ]
    for path in candidates:
        if not path or not Path(path).exists():
            continue
        try:
            if subprocess.run([path, "--version"], capture_output=True, timeout=10).returncode == 0:
                return str(path)
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def _make_yogc_wrapper(tmp_path: Path) -> str:
    """Create a platform-native executable wrapper around fake_yogc.py."""
    if os.name == "nt":
        wrapper = tmp_path / "yogc_fake.bat"
        wrapper.write_text(f'@echo off\r\n"{sys.executable}" "{FAKE_YOGC}" ok %*\r\n', encoding="utf-8")
    else:
        wrapper = tmp_path / "yogc_fake.sh"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_YOGC}" ok "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
    return str(wrapper)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


@pytest.fixture()
def sidecar_env(tmp_path: Path):
    """Build a signed bundle, start `yog_platform serve`, and yield (base_url, audit_path)."""
    key_dir = tmp_path / "keys"
    policy_dir = tmp_path / "policies"
    policy_dir.mkdir()
    (policy_dir / "main.yog").write_text(
        "version 2\n"
        "fact e2e_policy(1)\n",
        encoding="utf-8",
    )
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

    yogc_bin = _find_real_yogc() or _make_yogc_wrapper(tmp_path)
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
        ],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    ready = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            stdout, stderr = proc.communicate()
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
        stdout, stderr = proc.communicate()
        pytest.fail(f"yog_platform serve did not become healthy:\n{stdout}\n{stderr}")

    try:
        yield base_url, audit_path
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def test_e2e_decisions_and_audit(sidecar_env):
    """Verify ALLOW, DENY, REQUIRE_APPROVAL decisions and audit log entries."""
    base_url, audit_path = sidecar_env

    # 1. ALLOW
    status, allow_body = _http_json(
        f"{base_url}/v1/check",
        {"principal": "alice", "action": "read", "resource": "ok_doc"},
    )
    assert status == 200
    assert allow_body["decision"] == "ALLOW"

    # 2. DENY
    status, deny_body = _http_json(
        f"{base_url}/v1/check",
        {"principal": "alice", "action": "read", "resource": "secret_doc"},
    )
    assert status == 200
    assert deny_body["decision"] == "DENY"

    # 3. REQUIRE_APPROVAL
    status, approval_body = _http_json(
        f"{base_url}/v1/check",
        {"principal": "alice", "action": "deploy", "resource": "deploy"},
    )
    assert status == 200
    assert approval_body["decision"] == "REQUIRE_APPROVAL"

    # 4. Audit log verification
    assert audit_path.exists(), "audit log file was not created"
    entries = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    decisions = [e.get("decision") for e in entries]
    assert decisions == ["ALLOW", "DENY", "REQUIRE_APPROVAL"]
