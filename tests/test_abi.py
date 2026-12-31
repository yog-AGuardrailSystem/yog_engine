"""The public C ABI must match the frozen 1.0 manifest.

``abi/yog-1.0.json`` is the contract that bindings and embedders compile
against.  This module fails when ``yog/include/api/yog.h`` changes without a
deliberate ABI decision (see ``docs/ABI_POLICY.md``), and it checks the built
shared library exports every function the manifest promises.

Layout sizes and offsets are asserted on every platform by
``yog/tests/api/test_v2.c``; this test covers the declarations, enum values and
exported names that a binding mirrors by hand.
"""
from __future__ import annotations

import ctypes
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "abi" / "yog-1.0.json"


def _load_tool():
    spec = importlib.util.spec_from_file_location("abi_snapshot", ROOT / "tools" / "abi_snapshot.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


abi_snapshot = _load_tool()


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _is_sanitized_build(root: Path) -> bool:
    sanitized = ("debug", "asan", "ubsan", "tsan", "fuzz")
    if any(tag in root.name.lower() for tag in sanitized):
        return True
    cache = root / "CMakeCache.txt"
    if not cache.is_file():
        return False
    try:
        text = cache.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for line in text.splitlines():
        if line.startswith("YOG_SANITIZE:"):
            _, _, value = line.partition("=")
            if value.strip().upper() not in ("", "OFF", "0", "FALSE", "NO"):
                return True
    return False


def _shared_library() -> str | None:
    names = ["yog.dll", "libyog.dylib", "libyog.so"]
    preferred = os.environ.get("YOG_LIBRARY")
    if preferred and Path(preferred).is_file():
        return preferred
    # Prefer unsanitized release builds: loading an ASan-instrumented library into the unsanitized
    # Python test process makes the ASan runtime exit before pytest can report a result.
    roots = [ROOT / "yog" / "build-release", ROOT / "yog" / "build"]
    roots += sorted(p for p in ROOT.glob("yog/build*") if p not in roots)
    for root in roots:
        if _is_sanitized_build(root):
            continue
        for name in names:
            for candidate in sorted(root.rglob(name)):
                if candidate.is_file():
                    return str(candidate)
    return None


def test_manifest_matches_the_public_header():
    problems = abi_snapshot._difference(_manifest(), abi_snapshot.snapshot())
    assert not problems, "ABI drift:\n" + "\n".join(problems)


def test_manifest_is_the_frozen_1_0_surface():
    manifest = _manifest()
    assert set(manifest) == {"enums", "structs", "opaque", "functions"}
    assert manifest["enums"]["YogDecision"] == {
        "YOG_ALLOW": 0,
        "YOG_DENY": 1,
        "YOG_REQUIRE_APPROVAL": 2,
    }
    # A removal or rename is a breaking change; additions require a new manifest
    # and a versioning decision, never a silent edit.
    expected_functions = {
        "yog_check", "yog_check_json", "yog_compile", "yog_decision_name",
        "yog_error_to_json", "yog_free", "yog_get_limits", "yog_module",
        "yog_policy_version", "yog_result_free", "yog_result_to_json",
        "yog_run_queries", "yog_set_limits", "yog_string_free", "yog_version",
    }
    assert set(manifest["functions"]) == expected_functions


def test_every_struct_used_by_value_is_frozen():
    manifest = _manifest()
    # Callers allocate these structs themselves, so their fields are ABI.
    assert set(manifest["structs"]) == {
        "YogError", "YogLimits", "YogObligation", "YogObligationArg", "YogResult",
    }
    assert manifest["structs"]["YogError"][-1] == "char message[192]"
    assert manifest["opaque"] == ["Yog", "YogModule"]


@pytest.mark.skipif(_shared_library() is None, reason="no built shared library (build yog/build*)")
def test_shared_library_exports_every_frozen_function():
    library = ctypes.CDLL(_shared_library())
    missing = [name for name in _manifest()["functions"] if not hasattr(library, name)]
    assert not missing, f"shared library does not export: {missing}"


def test_shared_library_fallback_skips_sanitized_builds(tmp_path, monkeypatch):
    import sys
    monkeypatch.delenv("YOG_LIBRARY", raising=False)
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    (tmp_path / "yog" / "build-debug").mkdir(parents=True)
    (tmp_path / "yog" / "build-debug" / "libyog.so").write_bytes(b"sanitized")
    assert _shared_library() is None
    (tmp_path / "yog" / "build-custom").mkdir()
    (tmp_path / "yog" / "build-custom" / "libyog.so").write_bytes(b"plain")
    assert _shared_library() == str(tmp_path / "yog" / "build-custom" / "libyog.so")


@pytest.mark.parametrize("sanitize", ["ON", "thread"])
def test_shared_library_fallback_skips_sanitized_plain_build(tmp_path, monkeypatch, sanitize):
    import sys
    monkeypatch.delenv("YOG_LIBRARY", raising=False)
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    build = tmp_path / "yog" / "build"
    build.mkdir(parents=True)
    (build / "CMakeCache.txt").write_text(f"YOG_SANITIZE:BOOL={sanitize}\n", encoding="utf-8")
    (build / "libyog.so").write_bytes(b"sanitized")
    assert _shared_library() is None
    release = tmp_path / "yog" / "build-release"
    release.mkdir()
    (release / "libyog.so").write_bytes(b"release")
    assert _shared_library() == str(release / "libyog.so")


def test_check_mode_exits_zero_on_a_matching_tree():
    assert abi_snapshot.main(["--check"]) == 0
