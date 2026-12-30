"""Gate repository-controlled claim evidence before release.

The release quality gate (A3-3, issue #52) enforces the parts of the claims
contract that live in this repository:

* ``docs/CLAIMS_VERIFICATION.md`` has a real verdict for each of the six
  decision-contract claims and no ``PLACEHOLDER``/``TBD`` markers.
* ``README.md`` does not use an unqualified denylist phrase.  A phrase on a
  line that also states a limit (for example "not production-ready") is allowed.
* The frozen C ABI manifest matches the public header
  (``tools/abi_snapshot.py --check``).
* The version manifests match the C header
  (``tests/test_versions.py``).

It deliberately does not satisfy the external gates: the independent security
review (#38), legal review (#47), live validation runs (#48) and external beta
programme (#49) are printed for visibility only and never decide the exit code.

Usage::

    python tools/claims_gate.py --root .
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLAIMS_DOC = Path("docs") / "CLAIMS_VERIFICATION.md"
README = Path("README.md")
REQUIRED_CLAIMS = range(1, 7)

EXTERNAL_GATES = (
    (38, "Native security validation and independent security review"),
    (47, "Legal review: licence, NOTICE, dependencies and audit-log retention"),
    (48, "External validation runs: live LLM ASR and live OpenFGA comparison"),
    (49, "External beta programme"),
)

PLACEHOLDER_RE = re.compile(r"\b(?:PLACEHOLDER|TBD)\b", re.IGNORECASE)
ALLOWED_VERDICT_RE = re.compile(
    r"^(?:Verified(?:\s+with\s+limits)?|Partial|External)\b", re.IGNORECASE
)
SUMMARY_ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|")

DENYLIST_PATTERNS = (
    ("production-ready", re.compile(r"production[\s-]ready\b", re.IGNORECASE)),
    ("proven", re.compile(r"\bproven\b", re.IGNORECASE)),
    ("injection-proof", re.compile(r"injection[\s-]proof\b", re.IGNORECASE)),
    ("faster than", re.compile(r"\bfaster\s+than\b", re.IGNORECASE)),
)
# A line that states a limit qualifies a denylist phrase on that same line.
LIMIT_MARKER_RE = re.compile(
    r"\b(?:not|no|never|cannot|can't|without|only|except\w*|limit\w*|"
    r"unverified|experimental|partial\w*|scope\w*|caveat\w*|does\s+not|"
    r"do\s+not|isn't|aren't|non-goal)\b",
    re.IGNORECASE,
)


def _clean_cell(value: str) -> str:
    return re.sub(r"[*_`]", "", value).strip()


def _summary_rows(text: str) -> list[tuple[int, str, str]]:
    """Return ``(number, claim, verdict)`` rows from the Claims Summary table."""
    rows: list[tuple[int, str, str]] = []
    in_summary = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            if in_summary:
                break
            in_summary = stripped == "## Summary"
            continue
        if not in_summary:
            continue
        match = SUMMARY_ROW_RE.match(stripped)
        if match:
            rows.append((int(match.group(1)), match.group(2).strip(), match.group(3).strip()))
    return rows


def check_claims_verification(path: Path) -> list[str]:
    """Return problems with the claims verification document; empty means pass."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: cannot read claims verification document: {exc}"]

    problems: list[str] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for match in PLACEHOLDER_RE.finditer(line):
            problems.append(
                f"{path}:{line_number}: placeholder marker '{match.group(0)}' is not allowed"
            )

    rows = _summary_rows(text)
    seen: set[int] = set()
    for number, _claim, raw_verdict in rows:
        if number in seen:
            problems.append(f"{path}: duplicate verdict row for claim {number}")
            continue
        seen.add(number)
        verdict = _clean_cell(raw_verdict)
        if not verdict:
            problems.append(f"{path}: claim {number} has an empty verdict")
        elif PLACEHOLDER_RE.search(verdict):
            problems.append(f"{path}: claim {number} has placeholder verdict '{verdict}'")
        elif not ALLOWED_VERDICT_RE.match(verdict):
            problems.append(
                f"{path}: claim {number} has unrecognized verdict '{verdict}' "
                "(expected Verified, Verified with limits, Partial or External)"
            )
    for number in REQUIRED_CLAIMS:
        if number not in seen:
            problems.append(f"{path}: missing verdict for claim {number}")
    return problems


def check_readme(path: Path) -> list[tuple[int, str, str]]:
    """Return ``(line_number, phrase, line_text)`` violations in README."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [(0, "read error", f"{path}: cannot read README: {exc}")]
    violations: list[tuple[int, str, str]] = []
    for line_number, line in enumerate(lines, start=1):
        if LIMIT_MARKER_RE.search(line):
            continue
        for phrase, pattern in DENYLIST_PATTERNS:
            if pattern.search(line):
                violations.append((line_number, phrase, line.strip()))
    return violations


def _run(command: list[str], root: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        command,
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (proc.stdout + proc.stderr).strip()
    return proc.returncode == 0, output


def _tail(output: str, limit: int = 12) -> str:
    lines = [line for line in output.splitlines() if line.strip()]
    return "\n".join(lines[-limit:])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="repository root to check (default: the checkout containing this tool)",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()

    failures = 0
    print("Repository evidence (gate-enforced):")

    claims_path = root / CLAIMS_DOC
    claims_problems = check_claims_verification(claims_path)
    if claims_problems:
        failures += 1
        print(f"  [FAIL] Claims verification ({CLAIMS_DOC.as_posix()}):")
        for problem in claims_problems:
            print(f"         - {problem}")
    else:
        print(
            f"  [PASS] Claims verification ({CLAIMS_DOC.as_posix()}): "
            "6/6 verdicts present, no placeholders"
        )

    readme_path = root / README
    readme_violations = check_readme(readme_path)
    if readme_violations:
        failures += 1
        print(f"  [FAIL] README denylist ({README.as_posix()}):")
        for line_number, phrase, line_text in readme_violations:
            if line_number == 0:
                print(f"         - {line_text}")
            else:
                print(f"         - line {line_number}: unqualified '{phrase}': {line_text}")
    else:
        print(f"  [PASS] README denylist ({README.as_posix()}): no unqualified phrases")

    abi_ok, abi_output = _run(
        [sys.executable, str(root / "tools" / "abi_snapshot.py"), "--check"], root
    )
    if abi_ok:
        print(f"  [PASS] Frozen C ABI: {abi_output.splitlines()[-1] if abi_output else 'matches manifest'}")
    else:
        failures += 1
        print("  [FAIL] Frozen C ABI (tools/abi_snapshot.py --check):")
        for line in _tail(abi_output).splitlines():
            print(f"         {line}")

    version_ok, version_output = _run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(root / "tests" / "test_versions.py"),
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        root,
    )
    if version_ok:
        summary = _tail(version_output, 1)
        print(f"  [PASS] Version manifests (tests/test_versions.py): {summary}")
    else:
        failures += 1
        print("  [FAIL] Version manifests (tests/test_versions.py):")
        for line in _tail(version_output).splitlines():
            print(f"         {line}")

    print()
    print("External gates (not satisfied by this repository gate; do not affect exit code):")
    for issue, title in EXTERNAL_GATES:
        print(f"  [EXTERNAL] #{issue} {title}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
