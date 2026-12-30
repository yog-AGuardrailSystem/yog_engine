"""CLI tests for `python -m yog_platform audit verify`."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from yog_platform import audit, cli


def _make_log(path, n: int = 3) -> tuple[str, int, str]:
    log_path = str(path)
    log = audit.AuditLog(log_path, clock=lambda: 1700000000)
    for i in range(n):
        log.append({"decision": "ALLOW", "request_hash": f"req-{i}"})
    return log_path, log.count, log.last_hash


def _run(argv: list[str], capsys) -> tuple[int, str, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_audit_verify_valid_log(tmp_path, capsys):
    log_path, count, last_hash = _make_log(tmp_path / "audit.log", n=3)
    code, out, err = _run(["audit", "verify", log_path], capsys)
    assert code == 0
    assert out.strip() == f"ok: {count} record(s), last_hash {last_hash}"
    assert err == ""


def test_audit_verify_with_matching_anchors(tmp_path, capsys):
    log_path, count, last_hash = _make_log(tmp_path / "audit.log", n=2)
    code, out, err = _run(
        [
            "audit",
            "verify",
            log_path,
            "--expected-count",
            str(count),
            "--expected-last-hash",
            last_hash,
        ],
        capsys,
    )
    assert code == 0
    assert out.strip() == f"ok: {count} record(s), last_hash {last_hash}"
    assert err == ""


def test_audit_verify_empty_log_and_zero_expected_count(tmp_path, capsys):
    empty = tmp_path / "empty.log"
    empty.write_text("", encoding="utf-8")
    code, out, err = _run(["audit", "verify", str(empty), "--expected-count", "0"], capsys)
    assert code == 0
    assert out.strip() == f"ok: 0 record(s), last_hash {audit.GENESIS}"
    assert err == ""


def test_audit_verify_rejects_tampered_log(tmp_path, capsys):
    log_file = tmp_path / "audit.log"
    _make_log(log_file, n=3)
    lines = log_file.read_text(encoding="utf-8").splitlines()
    edited = json.loads(lines[1])
    edited["decision"] = "DENY"
    log_file.write_text("\n".join([lines[0], json.dumps(edited), lines[2]]) + "\n", encoding="utf-8")

    code, out, err = _run(["audit", "verify", str(log_file)], capsys)
    assert code == 2
    assert out == ""
    assert "error:" in err
    assert "modified" in err


def test_audit_verify_rejects_truncated_log_via_expected_count(tmp_path, capsys):
    log_file = tmp_path / "audit.log"
    _make_log(log_file, n=3)
    lines = log_file.read_text(encoding="utf-8").splitlines()
    log_file.write_text("\n".join(lines[:2]) + "\n", encoding="utf-8")

    code, out, err = _run(
        ["audit", "verify", str(log_file), "--expected-count", "3"],
        capsys,
    )
    assert code == 2
    assert out == ""
    assert "error:" in err
    assert "truncated" in err


def test_audit_verify_rejects_wrong_last_hash(tmp_path, capsys):
    log_file = tmp_path / "audit.log"
    _make_log(log_file, n=2)

    code, out, err = _run(
        ["audit", "verify", str(log_file), "--expected-last-hash", "f" * 64],
        capsys,
    )
    assert code == 2
    assert out == ""
    assert "error:" in err
    assert "hash" in err


@pytest.mark.parametrize(
    "content,expected_msg",
    [
        ("not json\n", "not valid JSON"),
        ("\n", "blank line"),
    ],
)
def test_audit_verify_rejects_invalid_json_and_blank_line(tmp_path, capsys, content, expected_msg):
    log_file = tmp_path / "bad.log"
    log_file.write_text(content, encoding="utf-8")

    code, out, err = _run(["audit", "verify", str(log_file)], capsys)
    assert code == 2
    assert out == ""
    assert "error:" in err
    assert expected_msg in err


def test_audit_verify_rejects_reordered_or_deleted_record(tmp_path, capsys):
    log_file = tmp_path / "audit.log"
    _make_log(log_file, n=3)
    lines = log_file.read_text(encoding="utf-8").splitlines()
    log_file.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")

    code, out, err = _run(["audit", "verify", str(log_file)], capsys)
    assert code == 2
    assert out == ""
    assert "error:" in err
    assert "sequence" in err


def test_audit_verify_rejects_missing_file(tmp_path, capsys):
    missing = tmp_path / "does_not_exist.log"
    code, out, err = _run(["audit", "verify", str(missing)], capsys)
    assert code == 2
    assert out == ""
    assert "error:" in err


def test_python_module_audit_verify_subprocess(tmp_path):
    log_path, count, last_hash = _make_log(tmp_path / "audit.log", n=2)
    ok = subprocess.run(
        [sys.executable, "-m", "yog_platform", "audit", "verify", log_path],
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0
    assert ok.stdout.strip() == f"ok: {count} record(s), last_hash {last_hash}"
    assert ok.stderr == ""

    bad = subprocess.run(
        [sys.executable, "-m", "yog_platform", "audit", "verify", log_path, "--expected-count", "99"],
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 2
    assert bad.stdout == ""
    assert "error:" in bad.stderr
    assert "truncated" in bad.stderr
