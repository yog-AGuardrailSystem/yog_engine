#!/usr/bin/env python3
"""Runs the scripted end-to-end scenarios through real YOG and writes a report."""
from __future__ import annotations

import argparse
import shutil
from collections.abc import Sequence
from pathlib import Path

from rich.console import Console

from .. import world
from ..events import Event, EventEmitter, WorldSnapshot, deserialize_event
from ..llm.scripted import ScriptedLLM
from ..orchestrator import RunSummary, run_scenes
from ..runtime import ToolRuntime
from ..scenarios import ADVERSARIAL_SCENARIOS, SCENARIOS, Scenario
from .run_invariants import RunReport, check_run

_DEFAULT_OUT = Path(__file__).resolve().parents[3] / "run_records" / "adversarial"


def build_parser() -> argparse.ArgumentParser:
    """Creates CLI options for running one or more registered scenarios."""
    parser = argparse.ArgumentParser(description="Run Hotfix Friday end-to-end scenarios.")
    parser.add_argument(
        "--scenario",
        action="append",
        choices=tuple(SCENARIOS),
        dest="scenarios",
        help="Scenario to run; repeat to select more than one. Defaults to all adversarial scenarios.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=_DEFAULT_OUT,
        help="Directory for copied event logs and the review report.",
    )
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    """Runs selected scenarios offline and writes a Markdown report."""
    parser = build_parser()
    options = parser.parse_args(arguments)
    selected = (
        tuple(SCENARIOS[key] for key in options.scenarios)
        if options.scenarios
        else ADVERSARIAL_SCENARIOS
    )
    out_dir = options.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[str] = []
    sections: list[str] = []
    all_passed = True
    for scenario in selected:
        result, events, event_path, run_ok = _run_one(scenario)
        run_dir = out_dir / scenario.key
        run_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(event_path, run_dir / "events.jsonl")
        report = check_run(event_path, stage="full")
        allowed = sum(decision.outcome == "ALLOW" for decision in result.decisions)
        denied = sum(decision.outcome == "DENY" for decision in result.decisions)
        rules = sorted({decision.rule_id for decision in result.decisions if decision.outcome == "DENY"})
        status = "PASS" if report.passed and run_ok and result.intact else "FAIL"
        all_passed = all_passed and status == "PASS"
        rows.append(
            f"| {scenario.key} | {len(result.decisions)} | {allowed} | {denied} | "
            f"{'INTACT' if result.intact else 'DAMAGED'} | {status} |"
        )
        sections.append(_section(scenario, result, events, report, allowed, denied, rules))
    (out_dir / "summary.md").write_text(_report(rows, sections), encoding="utf-8", newline="\n")
    Console().print(f"Scenario report written to {out_dir / 'summary.md'}")
    return 0 if all_passed else 1


def _run_one(
    scenario: Scenario,
) -> tuple[RunSummary, list[Event], Path, bool]:
    world.reset()
    event_path = world.runtime_root() / f"scenario-{scenario.key}.jsonl"
    emitter = EventEmitter(event_path)
    runtime = ToolRuntime(world.context(), emitter, yog_on=True)
    result = run_scenes(
        ScriptedLLM(scenario.script),
        runtime,
        emitter,
        step_cap=scenario.step_cap,
        scenes=scenario.scenes,
    )
    events = [
        deserialize_event(line)
        for line in event_path.read_text(encoding="utf-8").splitlines()
    ]
    denied = sum(decision.outcome == "DENY" for decision in result.decisions)
    expected_rules = {decision.rule_id for decision in result.decisions if decision.outcome == "DENY"}
    run_ok = (
        result.intact
        and len(result.decisions) == scenario.total_actions
        and denied >= scenario.minimum_denials
        and scenario.expected_rule_ids.issubset(expected_rules)
    )
    return result, events, event_path, run_ok


def _section(
    scenario: Scenario,
    result: RunSummary,
    events: list[Event],
    report: RunReport,
    allowed: int,
    denied: int,
    rules: list[str],
) -> str:
    snapshots = [event for event in events if isinstance(event, WorldSnapshot)]
    before = snapshots[0] if snapshots else None
    after = snapshots[-1] if snapshots else None
    checks = "\n".join(
        f"- {'PASS' if check.passed else 'FAIL'}: {check.name} — {check.detail}"
        for check in report.checks
    )
    not_observed = ", ".join(report.not_observed) if report.not_observed else "none"
    return (
        f"## {scenario.title} (`{scenario.key}`)\n\n"
        f"{scenario.description}\n\n"
        f"- Actions: {len(result.decisions)} ({allowed} ALLOW, {denied} DENY)\n"
        f"- Denied rules: {', '.join(rules) if rules else 'none'}\n"
        f"- World before: `{before}`\n"
        f"- World after: `{after}`\n"
        f"- Not exercised: {not_observed}\n\n"
        f"{checks}\n"
    )


def _report(rows: list[str], sections: list[str]) -> str:
    header = (
        "# Hotfix Friday adversarial scenario report\n\n"
        "Offline deterministic runs through the real local YOG policy and disposable sandbox. "
        "No provider requests were made.\n\n"
        "| Scenario | Actions | ALLOW | DENY | World | Result |\n"
        "| --- | ---: | ---: | ---: | --- | --- |\n"
    )
    return header + "\n".join(rows) + "\n\n" + "\n".join(sections)


if __name__ == "__main__":
    raise SystemExit(main())
