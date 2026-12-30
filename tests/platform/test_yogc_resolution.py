"""Regression tests for explicit YOGC resolution (P0-3) and no silent skips (P0-2)."""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from _pytest.outcomes import Skipped

ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = ROOT / "tests" / "integration"
PLATFORM_DIR = ROOT / "tests" / "platform"


def _load_support():
    if str(INTEGRATION_DIR) not in sys.path:
        sys.path.insert(0, str(INTEGRATION_DIR))
    if str(PLATFORM_DIR) not in sys.path:
        sys.path.insert(0, str(PLATFORM_DIR))
    import _support as support_mod

    return support_mod


_support = _load_support()


def _exe_name() -> str:
    return "yogc.exe" if os.name == "nt" else "yogc"


def _make_fake_build_yogc(root: Path, *, subdir: str = "build") -> Path:
    exe = root / "yog" / subdir / _exe_name()
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(b"fake-yogc")
    return exe


def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("YOGC", "CI", "YOG_REQUIRE_ENGINE"):
        monkeypatch.delenv(var, raising=False)


def _mock_probe(monkeypatch: pytest.MonkeyPatch, valid_paths: set[Path], *, exc: Exception | None = None):
    probed: list[str] = []

    def fake_run(cmd, *args, **kwargs):
        probed.append(cmd[0])
        if exc is not None:
            raise exc
        code = 0 if Path(cmd[0]).resolve() in {p.resolve() for p in valid_paths} else 1
        return subprocess.CompletedProcess(cmd, code, stdout=b"yogc test", stderr=b"")

    monkeypatch.setattr(_support.subprocess, "run", fake_run)
    return probed


def test_explicit_missing_yogc_does_not_fall_back_to_build_dir(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    stale = _make_fake_build_yogc(tmp_path)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    probed = _mock_probe(monkeypatch, {stale})

    missing = tmp_path / "does-not-exist" / _exe_name()
    monkeypatch.setenv("YOGC", str(missing))

    assert _support.find_yogc() is None
    assert probed == []


def test_explicit_failing_yogc_does_not_fall_back_to_build_dir(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    stale = _make_fake_build_yogc(tmp_path)
    bad = tmp_path / "bad-yogc" / _exe_name()
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"not-valid")

    monkeypatch.setattr(_support, "ROOT", tmp_path)
    probed = _mock_probe(monkeypatch, {stale})
    monkeypatch.setenv("YOGC", str(bad))

    assert _support.find_yogc() is None
    assert probed == [str(bad)]


def test_explicit_directory_yogc_does_not_fall_back_to_build_dir(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    stale = _make_fake_build_yogc(tmp_path)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    probed = _mock_probe(monkeypatch, {stale})
    monkeypatch.setenv("YOGC", str(tmp_path))

    assert _support.find_yogc() is None
    assert probed == []


def test_explicit_valid_yogc_is_returned(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    _make_fake_build_yogc(tmp_path)
    chosen = tmp_path / "explicit" / _exe_name()
    chosen.parent.mkdir(parents=True, exist_ok=True)
    chosen.write_bytes(b"real")

    monkeypatch.setattr(_support, "ROOT", tmp_path)
    probed = _mock_probe(monkeypatch, {chosen})
    monkeypatch.setenv("YOGC", str(chosen))

    assert _support.find_yogc() == str(chosen.resolve())
    assert probed == [str(chosen)]


@pytest.mark.parametrize("yogc_value", [None, ""])
def test_unset_or_empty_yogc_discovers_build_dir(tmp_path, monkeypatch, yogc_value):
    _clear_env(monkeypatch)
    built = _make_fake_build_yogc(tmp_path)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    _mock_probe(monkeypatch, {built})
    if yogc_value is not None:
        monkeypatch.setenv("YOGC", yogc_value)

    assert _support.find_yogc() == str(built.resolve())


@pytest.mark.parametrize("env_var", ["CI", "YOG_REQUIRE_ENGINE"])
@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "Yes", " true "])
def test_require_yogc_fails_when_required(tmp_path, monkeypatch, env_var, value):
    _clear_env(monkeypatch)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    monkeypatch.setenv(env_var, value)

    assert _support.engine_required() is True
    with pytest.raises(pytest.fail.Exception):
        _support.require_yogc()


@pytest.mark.parametrize("env_var", ["CI", "YOG_REQUIRE_ENGINE"])
@pytest.mark.parametrize("value", ["", "0", "false", "no"])
def test_require_yogc_skips_when_not_required(tmp_path, monkeypatch, env_var, value):
    _clear_env(monkeypatch)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    monkeypatch.setenv(env_var, value)

    assert _support.engine_required() is False
    with pytest.raises(Skipped):
        _support.require_yogc()


def test_require_yogc_skips_when_env_unset(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setattr(_support, "ROOT", tmp_path)

    assert _support.engine_required() is False
    with pytest.raises(Skipped):
        _support.require_yogc()


def test_require_yogc_fails_with_explicit_bad_path_when_required(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    stale = _make_fake_build_yogc(tmp_path)
    monkeypatch.setattr(_support, "ROOT", tmp_path)
    _mock_probe(monkeypatch, {stale})

    missing = tmp_path / "missing" / _exe_name()
    monkeypatch.setenv("YOGC", str(missing))
    monkeypatch.setenv("YOG_REQUIRE_ENGINE", "1")

    with pytest.raises(pytest.fail.Exception) as exc_info:
        _support.require_yogc()
    assert str(missing) in str(exc_info.value)


def test_require_yogc_returns_valid_executable_when_required(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    chosen = tmp_path / "explicit" / _exe_name()
    chosen.parent.mkdir(parents=True, exist_ok=True)
    chosen.write_bytes(b"real")

    monkeypatch.setattr(_support, "ROOT", tmp_path)
    _mock_probe(monkeypatch, {chosen})
    monkeypatch.setenv("YOGC", str(chosen))
    monkeypatch.setenv("CI", "true")

    assert _support.require_yogc() == str(chosen.resolve())


@pytest.mark.parametrize("module_name", ["test_real_engine", "test_decision_replay"])
def test_platform_engine_modules_reuse_shared_find_yogc(module_name):
    mod = importlib.import_module(module_name)
    assert mod.find_yogc is _support.find_yogc


@pytest.mark.parametrize(
    "target",
    [
        "tests/platform/test_real_engine.py::test_gateway_enforces_with_the_c_engine",
        "tests/platform/test_decision_replay.py::test_allow_and_deny_are_not_vacuous",
        "tests/platform/test_delegation.py::test_the_c_engine_agrees_with_the_reference",
        "tests/soak/test_soak.py::test_soak_keeps_decisions_stable_and_the_audit_chain_intact",
        "tests/security/red_team/test_bypass.py",
    ],
)
def test_engine_tests_fail_instead_of_skipping_when_required(tmp_path, target):
    env = dict(os.environ)
    env.pop("CI", None)
    env["YOG_REQUIRE_ENGINE"] = "1"
    env["YOGC"] = str(tmp_path / "nonexistent-yogc")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", target, "-q", "--tb=short"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode != 0, output
    assert "skipped" not in output.lower(), output
    assert "failed" in output.lower() or "error" in output.lower(), output


def test_delegation_pure_tests_still_collect_and_pass_when_required_without_yogc(tmp_path):
    env = dict(os.environ)
    env.pop("CI", None)
    env["YOG_REQUIRE_ENGINE"] = "1"
    env["YOGC"] = str(tmp_path / "nonexistent-yogc")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/platform/test_delegation.py",
         "-k", "not test_the_c_engine_agrees_with_the_reference", "-q"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_engine_test_skips_locally_when_not_required_and_missing(tmp_path):
    env = dict(os.environ)
    env.pop("CI", None)
    env.pop("YOG_REQUIRE_ENGINE", None)
    env["YOGC"] = str(tmp_path / "nonexistent-yogc")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest",
         "tests/platform/test_delegation.py::test_the_c_engine_agrees_with_the_reference", "-q"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert "skipped" in output.lower(), output
