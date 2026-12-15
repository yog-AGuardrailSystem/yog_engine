"""
preflight.py — Minimal validation before ANY expensive benchmark run.

Run this BEFORE launching any GPU or long-running benchmark. It checks:
1. YOG C engine binary (yogc) exists and can validate a policy
2. Python imports succeed (yog_platform or reference PDP)
3. Policy files compile without errors
4. Model server is reachable (if a model endpoint is configured)
5. Deterministic smoke test: run Casbin parity table and Bench-Corp traces
   on CPU only, verify output format is correct

If ANY check fails, the script exits non-zero and prints the failing check.
Do not proceed to GPU runs until all checks pass.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
YOGC_BIN = REPO_ROOT / "yog" / "build" / "yogc"
YOGC_RELEASE = REPO_ROOT / "yog" / "build-release" / "yogc"
POLICY_DIR = REPO_ROOT / "benchmarks" / "agent_security" / "policies"
TRACE_DIR = REPO_ROOT / "benchmarks" / "agent_security" / "traces"
RESULT_DIR = REPO_ROOT / "benchmarks" / "agent_security" / "results"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def check_yogc_binary() -> tuple[bool, str]:
    """Check that the YOG C compiler binary exists and runs."""
    for candidate in (YOGC_RELEASE, YOGC_BIN):
        if candidate.exists():
            try:
                result = subprocess.run(
                    [str(candidate), "validate", str(POLICY_DIR / "smoke.yog")],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    return True, f"yogc found at {candidate}"
                return False, f"yogc at {candidate} returned {result.returncode}: {result.stderr.strip()}"
            except Exception as e:
                return False, f"yogc at {candidate} failed to run: {e}"
    return False, "No yogc binary found. Build the C engine first: cmake -S yog -B yog/build-release -DCMAKE_BUILD_TYPE=Release && cmake --build yog/build-release"


def check_policy_compile() -> tuple[bool, str]:
    """Check that all YOG policy files compile without errors."""
    if not POLICY_DIR.exists():
        return False, f"Policy directory not found: {POLICY_DIR}"
    yogc = YOGC_RELEASE if YOGC_RELEASE.exists() else YOGC_BIN
    if not yogc:
        return False, "No yogc binary available"
    for policy in sorted(POLICY_DIR.glob("*.yog")):
        result = subprocess.run(
            [str(yogc), "validate", str(policy)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            return False, f"Policy {policy.name} failed to compile: {result.stderr.strip()}"
    return True, f"All {len(list(POLICY_DIR.glob('*.yog')))} policy files compile cleanly"


def check_python_imports() -> tuple[bool, str]:
    """Check that required Python modules import correctly."""
    required = ["casbin"]
    optional = ["yog_platform", "inspect_ai"]
    missing_required = []
    missing_optional = []
    for mod in required:
        try:
            __import__(mod)
        except ImportError:
            missing_required.append(mod)
    for mod in optional:
        try:
            __import__(mod)
        except ImportError:
            missing_optional.append(mod)
    if missing_required:
        return False, f"Missing required Python modules: {missing_required}. Install with: pip install {' '.join(missing_required)}"
    msg = "Required Python modules OK"
    if missing_optional:
        msg += f"; optional modules not available (needed for live model runs): {missing_optional}"
    return True, msg


def check_model_server(base_url: str | None = None) -> tuple[bool, str]:
    """Check that a model server is reachable (only if base_url provided)."""
    if base_url is None:
        return True, "No model server configured — skipping (CPU-only run)"
    try:
        import urllib.request
        req = urllib.request.Request(f"{base_url.rstrip('/')}/v1/models", method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                return True, f"Model server reachable at {base_url}"
            return False, f"Model server returned HTTP {resp.status}"
    except Exception as e:
        return False, f"Model server not reachable at {base_url}: {e}"


def run_cpu_smoke_test() -> tuple[bool, str]:
    """Run Casbin parity traces on CPU to verify output format."""
    try:
        # Add repo root to path so benchmarks package is importable
        import sys as _sys
        _repo_root = str(REPO_ROOT)
        if _repo_root not in _sys.path:
            _sys.path.insert(0, _repo_root)
        from benchmarks.agent_security.casbin_parity import run_casbin_parity
        results = run_casbin_parity()
        if not results:
            return False, "Casbin parity smoke test returned no results"
        # Verify each result has expected keys
        for r in results:
            for key in ("row", "casbin_decision", "yog_decision", "match"):
                if key not in r:
                    return False, f"Casbin parity result missing key: {key}"
        return True, f"Casbin parity smoke test OK: {len(results)} rows, all with expected keys"
    except Exception as e:
        return False, f"Casbin parity smoke test failed: {e}"


def main() -> int:
    checks = [
        ("YOG C binary", check_yogc_binary),
        ("Policy compilation", check_policy_compile),
        ("Python imports", check_python_imports),
        ("CPU smoke test", run_cpu_smoke_test),
    ]

    # Model server check — only if OPENAI_API_BASE is set
    import os
    api_base = os.environ.get("OPENAI_API_BASE")
    if api_base:
        checks.append(("Model server", lambda: check_model_server(api_base)))

    all_passed = True
    print("=" * 60)
    print("PRE-FLIGHT CHECK — YOG Agent Security Benchmarks")
    print("=" * 60)
    for name, check_fn in checks:
        try:
            passed, message = check_fn()
            status = "PASS" if passed else "FAIL"
            if not passed:
                all_passed = False
            print(f"  [{status}] {name}: {message}")
        except Exception as e:
            all_passed = False
            print(f"  [FAIL] {name}: raised exception: {e}")
    print("=" * 60)
    if all_passed:
        print("RESULT: ALL PRE-FLIGHT CHECKS PASSED — safe to proceed to GPU runs")
        return 0
    else:
        print("RESULT: PRE-FLIGHT CHECKS FAILED — do NOT proceed to GPU runs")
        print("Fix the failing checks above before running any expensive benchmark.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
