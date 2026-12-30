#!/usr/bin/env python3
"""Detect changes that make a branch look better than it is.

    python tools/gates/integrity.py --base origin/main

In CI this file and approvals.txt are taken from the BASE branch, so a pull
request cannot weaken its own check.  approvals.txt lines (owner-edited only):
    remove-test <pytest node id>
    allow-line <path> <exact stripped source line>
    weaken <path>
    refactor <branch name>
"""
from __future__ import annotations

import argparse, re, subprocess, sys, tempfile
from pathlib import Path

PROTECTED = (".github/", "tools/gates/", ".claude/", "CLAUDE.md", "AGENTS.md", "conftest.py",
             "tests/golden/", "abi/", "yog/tests/conformance/")
SUSPECT = re.compile(
    r"pytest\.(skip|xfail|importorskip)|mark\.(skip|skipif|xfail)|unittest\.skip|continue-on-error|"
    r"\|\|\s*(true|exit 0)|--no-verify|-Wno-|diagnostic ignored|no_sanitize|#\s*noqa|type:\s*ignore|"
    r"assert\s+True\b|DISABLED TRUE|WILL_FAIL")
ASSERT = re.compile(r"\bassert\w*\b|\bCHECK\w*\s*\(|\bEXPECT\w*\s*\(|pytest\.raises|add_test\s*\(")
SOURCE = ("yog/src/", "yog/include/", "yog_platform/", "bindings/", "reference/")
TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*$")


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--approvals", help="defaults to the copy stored on the base revision")
    ap.add_argument("--branch", default="")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()

    def git(*args, check=True):
        r = run(["git", *args], repo)
        if check and r.returncode:
            sys.exit(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout

    base = git("merge-base", a.base, "HEAD").strip()
    branch = a.branch or git("rev-parse", "--abbrev-ref", "HEAD").strip()
    text = Path(a.approvals).read_text() if a.approvals else git(
        "show", f"{a.base}:tools/gates/approvals.txt", check=False)
    ok = {l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")}
    changed = git("diff", "--name-only", "--no-renames", base, "HEAD").split()
    fail, review = [], []

    for path in changed:
        if path.startswith(PROTECTED) or path in PROTECTED:
            review.append(f"protected path changed, owner must read the diff: {path}")
        added = [l[1:].strip() for l in git("diff", "-U0", base, "HEAD", "--", path).splitlines()
                 if l.startswith("+") and not l.startswith("+++")]
        if not path.endswith((".md", ".txt")) or path.endswith("CMakeLists.txt"):
            if not path.startswith("tools/gates/"):
                for line in added:
                    if SUSPECT.search(line) and f"allow-line {path} {line}" not in ok:
                        fail.append(f"new suppression or skip in {path}: {line}")
        if TEST_PATH.search(path) or path.endswith("CMakeLists.txt"):
            before = len(ASSERT.findall(git("show", f"{base}:{path}", check=False)))
            after = len(ASSERT.findall(git("show", f"HEAD:{path}", check=False)))
            if after < before and f"weaken {path}" not in ok:
                fail.append(f"assertions/tests reduced in {path}: {before} -> {after}")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        old, new = Path(tmp) / "base", Path(tmp) / "head"
        for folder, rev in ((old, base), (new, git("rev-parse", "HEAD").strip())):
            subprocess.check_call(["git", "clone", "-q", "--no-hardlinks", str(repo), str(folder)])
            subprocess.check_call(["git", "-C", str(folder), "checkout", "-q", rev])

        def collect(folder):
            r = run([sys.executable, "-m", "pytest", "yog/tests", "tests", "--ignore=tests/integration",
                     "--collect-only", "-q", "-p", "no:cacheprovider"], folder)
            if r.returncode not in (0, 5):
                fail.append(f"test collection failed in {folder.name}:\n{r.stdout[-2000:]}")
            # Parametrized ids can contain the checkout path; normalize it (including escaped backslashes on Windows)
            return {
                l.replace(str(folder).replace("\\", "\\\\"), "<repo>")
                 .replace(str(folder), "<repo>")
                 .replace(folder.as_posix(), "<repo>")
                for l in r.stdout.splitlines() if "::" in l
            }

        before, after = collect(old), collect(new)
        for test in sorted(before - after):
            if f"remove-test {test}" not in ok:
                fail.append(f"test disappeared: {test}")

        source_changed = [p for p in changed if p.startswith(SOURCE) and not TEST_PATH.search(p)]
        fresh = sorted(t.replace("<repo>", old.as_posix()) for t in after - before)
        if source_changed and f"refactor {branch}" not in ok:
            if not fresh and not any(p.startswith("yog/tests/") for p in changed):
                fail.append("source changed but no new test was added")
            elif fresh:
                # New Python tests must fail when run against the old source.
                for path in changed:
                    if TEST_PATH.search(path) and (new / path).is_file():
                        (old / path).parent.mkdir(parents=True, exist_ok=True)
                        (old / path).write_bytes((new / path).read_bytes())
                run(["cmake", "-S", "yog", "-B", "yog/build-base", "-DCMAKE_BUILD_TYPE=Release"], old)
                built = run(["cmake", "--build", "yog/build-base", "--config", "Release", "--parallel"], old)
                if built.returncode:
                    review.append("base engine did not build with head tests; check fail-before by hand")
                r = run([sys.executable, "-m", "pytest", *fresh, "-q", "-rpfs", "-p", "no:cacheprovider"], old)
                if r.returncode == 0:
                    fail.append("every new test already passes without the source change:\n" + r.stdout[-2000:])
                else:
                    review.append("fail-before run on base source (check the failures are the intended ones):\n"
                                  + r.stdout[-3000:])
            else:
                review.append("only C tests changed: verifier must show them failing on the base source")

    for item in review:
        print("REVIEW:", item)
    for item in fail:
        print("VIOLATION:", item)
    print(f"integrity: {len(fail)} violation(s), {len(review)} review item(s); "
          f"tests {len(before)} -> {len(after)}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
