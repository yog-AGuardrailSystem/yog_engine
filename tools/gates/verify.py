#!/usr/bin/env python3
"""One-command verification of a committed revision, from a fresh clone.

    python tools/gates/verify.py quick      # during development
    python tools/gates/verify.py full       # required before review and merge

Nothing from the working tree (stale builds, shadow packages) is used.
A missing tool, a failed step or an unexpected skip fails the run.
Evidence is written to evidence/verify-<tier>-<sha>.json.
"""
from __future__ import annotations

import argparse, json, os, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from pathlib import Path

WIN = os.name == "nt"
# (substring of the skip message, maximum number of skips allowed with it)
ALLOWED_SKIPS = {
    "could not import 'z3'": 1,
    "InjecAgent data not present": 2,
    "agentdojo not installed": 2,
    **({"Symlink creation is unavailable on this host": 1,
        "Symlinks are unavailable": 1} if WIN else {}),
}
ORACLES = [
    "yog/tests/differential/diff_vs_python.py",
    "yog/tests/conformance/run_conformance.py",
    "yog/tests/property/property_conformance.py",
    "yog/tests/differential/diff_v2.py",
    "yog/tests/differential/diff_small_models.py",
]


def sh(cmd, cwd, env, steps, name, timeout=3600):
    print(f"--- {name}: {' '.join(map(str, cmd))}", flush=True)
    start = time.time()
    try:
        code = subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout).returncode
    except FileNotFoundError:
        code = "MISSING TOOL"
    except subprocess.TimeoutExpired:
        code = "TIMEOUT"
    steps.append({"name": name, "cmd": [str(c) for c in cmd], "exit": code,
                  "seconds": round(time.time() - start, 1), "ok": code == 0})
    return code == 0


def check_junit(path, steps, name):
    if not path.exists():
        steps.append({"name": name, "ok": False, "exit": "no junit report"})
        return
    cases = list(ET.parse(path).iter("testcase"))
    seen, bad = {}, []
    for case in cases:
        skip = case.find("skipped")
        if skip is None:
            continue
        msg = f"{skip.get('message', '')} {skip.text or ''}"
        key = next((k for k in ALLOWED_SKIPS if k in msg), None)
        if key is None:
            bad.append(f"{case.get('classname')}::{case.get('name')}: {msg}")
        else:
            seen[key] = seen.get(key, 0) + 1
    bad += [f"{k}: {n} skips, limit {ALLOWED_SKIPS[k]}" for k, n in seen.items() if n > ALLOWED_SKIPS[k]]
    for line in bad:
        print("UNEXPECTED SKIP:", line)
    steps.append({"name": name, "ok": bool(cases) and not bad, "tests": len(cases),
                  "allowed_skips": sum(seen.values()), "unexpected_skips": bad})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tier", choices=["quick", "full"])
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()

    def git(*a):
        return subprocess.check_output(["git", "-C", str(repo), *a], text=True).strip()

    if git("status", "--porcelain", "--untracked-files=normal", "--", ".", ":!evidence"):
        print("FAIL: uncommitted or untracked files. Commit first; evidence must name a commit.")
        return 2
    sha = git("rev-parse", "HEAD")
    steps: list[dict] = []
    py = sys.executable
    with tempfile.TemporaryDirectory(prefix="yog-gate-", ignore_cleanup_errors=True) as tmp:
        src = Path(tmp) / "src"
        subprocess.check_call(["git", "clone", "-q", "--no-hardlinks", str(repo), str(src)])
        subprocess.check_call(["git", "-C", str(src), "checkout", "-q", sha])
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}

        def build(folder, config, extra=()):
            ok = sh(["cmake", "-S", "yog", "-B", f"yog/{folder}", f"-DCMAKE_BUILD_TYPE={config}", *extra],
                    src, env, steps, f"configure {folder}")
            return ok and sh(["cmake", "--build", f"yog/{folder}", "--config", config, "--parallel"],
                             src, env, steps, f"build {folder}")

        def exe(folder, config, name):
            base = src / "yog" / folder
            return base / config / f"{name}.exe" if WIN else base / name

        sh([py, "tools/abi_snapshot.py", "--check"], src, env, steps, "frozen C ABI")
        if build("build-debug", "Debug", [] if WIN else ["-DYOG_SANITIZE=ON"]):
            sh(["ctest", "--test-dir", "yog/build-debug", "-C", "Debug", "--output-on-failure",
                "--no-tests=error"], src, env, steps, "C tests (sanitized)")
        if build("build-release", "Release"):
            libdir = src / "yog" / "build-release" / ("Release" if WIN else "")
            lib = {"win32": "yog.dll", "darwin": "libyog.dylib"}.get(sys.platform, "libyog.so")
            env.update(YOGC=str(exe("build-release", "Release", "yogc")), YOG_LIB_DIR=str(libdir),
                       YOG_LIBRARY=str(libdir / lib), LD_LIBRARY_PATH=str(libdir))
            for script in ORACLES:
                sh([py, script, "--yogc", env["YOGC"]], src, env, steps, Path(script).stem)
            report = Path(tmp) / "unit.xml"
            sh([py, "-m", "pytest", "yog/tests", "tests", "--ignore=tests/integration", "-q",
                f"--junitxml={report}"], src, env, steps, "python tests")
            check_junit(report, steps, "python skip audit")
            if args.tier == "full":
                report = Path(tmp) / "bindings.xml"
                sh([py, "-m", "pytest", "bindings/python/tests", "-q", f"--junitxml={report}"],
                   src, env, steps, "python binding")
                check_junit(report, steps, "binding skip audit")
                sh(["cargo", "test", "--release", "--manifest-path", "bindings/rust/Cargo.toml"],
                   src, env, steps, "rust binding")
                sh(["docker", "build", "-f", "deploy/Dockerfile", "-t", "yog-sidecar:pilot-integration", "."],
                   src, env, steps, "container image")
                report = Path(tmp) / "integration.xml"
                sh([py, "-m", "pytest", "tests/integration", "-q", f"--junitxml={report}"],
                   src, env, steps, "integration (frameworks, HTTP, MCP, container)")
                check_junit(report, steps, "integration skip audit")
                if not WIN and build("build-fuzz", "RelWithDebInfo",
                                     ["-DCMAKE_C_COMPILER=clang", "-DYOG_FUZZ=ON", "-DYOG_SANITIZE=ON"]):
                    for target in ("fuzz_compile", "fuzz_builtin"):
                        corpus = Path(tmp) / f"corpus-{target}"
                        corpus.mkdir()
                        sh([str(src / "yog/build-fuzz" / target), str(corpus), "yog/tests/fuzz/seeds/compile",
                            f"-max_total_time={os.environ.get('YOG_FUZZ_SECONDS', '60')}", "-timeout=10",
                            f"-artifact_prefix={tmp}/{target}-"], src, env, steps, target)

    passed = bool(steps) and all(s["ok"] for s in steps)
    out = repo / "evidence"
    out.mkdir(exist_ok=True)
    (out / f"verify-{args.tier}-{sha}.json").write_text(json.dumps(
        {"sha": sha, "tier": args.tier, "platform": sys.platform, "passed": passed, "steps": steps}, indent=2))
    for s in steps:
        print(("PASS " if s["ok"] else "FAIL ") + s["name"])
    print(f"{'PASSED' if passed else 'FAILED'} {args.tier} {sha}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
