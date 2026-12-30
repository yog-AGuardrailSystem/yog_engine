"""The claim-verdict gate must fail on repository-controlled claim drift.

This test runs the same ``tools/claims_gate.py`` entry point that CI runs, and
exercises its failure paths with temporary README and claims documents.  The
external gates (#38, #47, #48, #49) are printed but must never decide the exit
code on their own.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_gate():
    spec = importlib.util.spec_from_file_location(
        "claims_gate", ROOT / "tools" / "claims_gate.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


claims_gate = _load_gate()


def _claims_doc(rows: dict[int, str]) -> str:
    lines = [
        "# Claims Verification",
        "",
        "## Summary",
        "",
        "| # | Claim | Verdict | Primary evidence |",
        "| --- | --- | --- | --- |",
    ]
    for number in sorted(rows):
        lines.append(f"| {number} | Claim {number} | {rows[number]} | test |")
    lines.append("")
    return "\n".join(lines)


def test_gate_passes_the_current_repository(capsys: pytest.CaptureFixture[str]):
    code = claims_gate.main(["--root", str(ROOT)])
    output = capsys.readouterr().out
    assert code == 0, output
    assert "Repository evidence" in output
    assert "External gates" in output
    for issue in (38, 47, 48, 49):
        assert f"#{issue}" in output
    assert "PASS" in output


def test_claims_doc_requires_all_six_verdicts(tmp_path: Path):
    doc = tmp_path / "CLAIMS_VERIFICATION.md"
    doc.write_text(_claims_doc({1: "**Verified**", 2: "**Partial**"}), encoding="utf-8")
    problems = claims_gate.check_claims_verification(doc)
    assert any("missing verdict for claim 3" in problem for problem in problems)
    assert any("missing verdict for claim 6" in problem for problem in problems)


def test_claims_doc_rejects_placeholders_and_unrecognised_verdicts(tmp_path: Path):
    complete = {number: "**Verified**" for number in range(1, 7)}
    for bad, expected in (("**PLACEHOLDER**", "placeholder"), ("TBD", "placeholder"), ("probably fine", "unrecognized")):
        doc = tmp_path / f"claims-{expected}-{abs(hash(bad))}.md"
        rows = dict(complete)
        rows[4] = bad
        doc.write_text(_claims_doc(rows), encoding="utf-8")
        problems = claims_gate.check_claims_verification(doc)
        assert any(expected in problem.lower() for problem in problems), problems


def test_claims_doc_accepts_verdict_variants(tmp_path: Path):
    doc = tmp_path / "CLAIMS_VERIFICATION.md"
    doc.write_text(
        _claims_doc({
            1: "**Verified**",
            2: "**Verified with limits**",
            3: "**Verified** (behavioural)",
            4: "**Partial**",
            5: "External",
            6: "verified",
        }),
        encoding="utf-8",
    )
    assert claims_gate.check_claims_verification(doc) == []


def test_readme_denylist_requires_a_limit_on_the_same_line(tmp_path: Path):
    readme = tmp_path / "README.md"
    readme.write_text(
        "\n".join([
            "Status: experimental, not production-ready.",
            "Provenance is tracked, not proof.",
            "No general superiority is claimed; faster than OPA only on one corpus.",
            "YOG is production-ready and proven secure.",
            "Injection-proof requests are guaranteed.",
            "YOG is faster than OPA on every workload.",
        ]),
        encoding="utf-8",
    )
    violations = claims_gate.check_readme(readme)
    flagged = {(line, phrase) for line, phrase, _ in violations}
    assert flagged == {
        (4, "production-ready"),
        (4, "proven"),
        (5, "injection-proof"),
        (6, "faster than"),
    }


def test_missing_claims_doc_is_a_repository_failure(tmp_path: Path):
    problems = claims_gate.check_claims_verification(tmp_path / "absent.md")
    assert len(problems) == 1
    assert "absent.md" in problems[0]


def test_bad_repository_exits_nonzero_and_still_lists_external_gates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    docs = tmp_path / "docs"
    docs.mkdir()
    complete = {number: "**Verified**" for number in range(1, 7)}
    (docs / "CLAIMS_VERIFICATION.md").write_text(_claims_doc(complete), encoding="utf-8")
    (tmp_path / "README.md").write_text("YOG is production-ready.\n", encoding="utf-8")

    code = claims_gate.main(["--root", str(tmp_path)])
    output = capsys.readouterr().out
    assert code != 0
    assert "FAIL" in output
    assert "README denylist" in output
    assert "unqualified 'production-ready'" in output
    assert "External gates" in output
    for issue in (38, 47, 48, 49):
        assert f"#{issue}" in output


def test_external_gates_do_not_fail_the_gate(tmp_path: Path):
    assert {issue for issue, _ in claims_gate.EXTERNAL_GATES} == {38, 47, 48, 49}
    assert all(title for _, title in claims_gate.EXTERNAL_GATES)
