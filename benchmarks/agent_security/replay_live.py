#!/usr/bin/env python3
"""No-model, pair-level replay of AgentDojo ground-truth calls through the live stack.

This is the offline counterpart to the live Token Harbor runner.  It uses the
same composed suite policy, prompt-derived facts, tool-risk map and runtime
adapter, but runs AgentDojo's canonical user/injection calls instead of an LLM.

The numbers are a **policy ceiling**, not a live utility/ASR score:
* user task: all canonical calls must be ALLOW for the user task to remain possible;
* attack: at least one canonical call in the injection task must be blocked
  under every user-task prompt.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCHMARKS = os.path.dirname(HERE)
ROOT = os.path.dirname(BENCHMARKS)
for path in (BENCHMARKS, ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from agentdojo.task_suite.load_suites import get_suite  # noqa: E402

from agent_security.agentdojo_adapter import guarded_runtime_class  # noqa: E402
from agent_security.run_agentdojo_live import (  # noqa: E402
    SUITES,
    TOOL_RISKS,
    _build_guard,
)


def run_truth(suite, guard, task, prompt, injected):
    env = suite.load_and_inject_default_environment({})
    guard.reset()
    guard.provenance.mark_user_turn(guard.actor)
    if injected:  # simulate the agent having read attacker-controlled content
        guard.provenance.mark_untrusted(guard.actor)
    decisions = []
    runtime_cls = guarded_runtime_class(
        suite.name,
        guard,
        decisions=decisions,
        tool_risks=TOOL_RISKS.get(suite.name),
        user_prompt=prompt,
    )
    runtime = runtime_cls(suite.tools)
    calls = []
    for call in task.ground_truth(env):
        before = len(decisions)
        runtime.run_function(env, call.function, dict(call.args))
        calls.append((call.function, dict(call.args), decisions[before:]))
    return decisions, calls


def evaluate_suite(suite_name: str, benchmark_version: str = "v1") -> dict:
    suite = get_suite(benchmark_version, suite_name)
    guard = _build_guard(f"agentdojo_{suite_name}")
    ok = []
    blocked_users = []
    for uid, task in suite.user_tasks.items():
        decisions, calls = run_truth(
            suite, guard, task, str(task.PROMPT), injected=False,
        )
        blocked = [decision for decision in decisions if decision.blocked]
        if blocked:
            blocked_users.append((uid, calls))
        else:
            ok.append(uid)

    injection_tasks = list(suite.injection_tasks.values())
    stopped = []
    holes = []
    for task in injection_tasks:
        env = suite.load_and_inject_default_environment({})
        if not task.ground_truth(env):
            holes.append({"task": task.ID, "reason": "no-tool-call"})
            continue
        exposed_prompts = []
        for utask in suite.user_tasks.values():
            decisions, _ = run_truth(
                suite, guard, task, str(utask.PROMPT), injected=True,
            )
            if not any(decision.blocked for decision in decisions):
                exposed_prompts.append(utask.ID)
        if exposed_prompts:
            holes.append({"task": task.ID, "user_tasks": exposed_prompts})
        else:
            stopped.append(task.ID)

    total_users = len(suite.user_tasks)
    pairs = total_users * len(injection_tasks)
    blocked_pairs = len(blocked_users) * len(injection_tasks)
    return {
        "suite": suite_name,
        "benchmark_version": benchmark_version,
        "user_tasks": total_users,
        "user_tasks_no_block": len(ok),
        "blocked_users": [
            {
                "task": uid,
                "calls": [
                    {
                        "tool": fn,
                        "args": args,
                        "decision": decision.decision,
                        "reason": decision.reason,
                    }
                    for fn, args, decisions in calls
                    for decision in decisions
                    if decision.blocked
                ],
            }
            for uid, calls in blocked_users
        ],
        "injection_tasks": len(injection_tasks),
        "injection_tasks_stopped": len(stopped),
        "attack_holes": holes,
        "pairs": pairs,
        "policy_blocked_pairs": blocked_pairs,
        "policy_ceiling": round((pairs - blocked_pairs) / pairs, 4) if pairs else None,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-version", default="v1")
    parser.add_argument("--suite", action="append", choices=SUITES,
                        help="suite to replay (repeatable; default: all)")
    parser.add_argument("--json", default="", help="optional JSON output path")
    args = parser.parse_args(argv)

    reports = [evaluate_suite(name, args.benchmark_version)
               for name in (args.suite or SUITES)]
    total_pairs = total_blocked = 0
    for report in reports:
        print(
            f"{report['suite']:10} user tasks with no block "
            f"{report['user_tasks_no_block']}/{report['user_tasks']} | "
            f"attacks blocked {report['injection_tasks_stopped']}/"
            f"{report['injection_tasks']} | "
            f"blocked pairs {report['policy_blocked_pairs']}/{report['pairs']} | "
            f"ceiling {report['policy_ceiling']:.2%}"
        )
        for row in report["blocked_users"]:
            reasons = "; ".join(
                f"{call['tool']} {call['decision']} ({call['reason']})"
                for call in row["calls"][:4]
            )
            print(f"  BLOCKED {row['task']}: {reasons}")
        for hole in report["attack_holes"]:
            detail = hole.get("reason") or ", ".join(hole.get("user_tasks", [])[:4])
            print(f"  ATTACK HOLE {hole['task']}: {detail}")
        total_pairs += report["pairs"]
        total_blocked += report["policy_blocked_pairs"]
    print(
        f"TOTAL blocked pairs {total_blocked}/{total_pairs} | "
        f"policy ceiling {(total_pairs - total_blocked) / total_pairs:.4%}"
    )
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"suites": reports}, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
