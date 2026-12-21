"""Checkpointed live AgentDojo run through an OpenAI-compatible endpoint (TokenHarbor).

Wraps ``benchmarks/agent_security/run_agentdojo_live.py`` without changing it:
same suite loading, YOG guard, attack and ``run_pair`` scoring.  Differences:

* the LLM is an AgentDojo ``OpenAILLM`` pointed at ``--base-url`` / ``--model-id``;
* every finished pair is appended to ``<out>.jsonl`` immediately, and a rerun
  skips pairs already there (resume after credits or rate limits run out);
* it stops after ``--max-consecutive-errors`` failed pairs in a row;
* the summary JSON/Markdown is rebuilt from the checkpoint after every pair.

Run from the repo root:
    python agentdojo_live_checkpointed.py --env ~/yog_work/.secrets/tokenharbor.env \
        --suite slack --model-id deepseek-v4.1-flash:free \
        --out ~/yog_work/agentdojo_live/slack_deepseek
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path.cwd()
for path in (ROOT, ROOT / "benchmarks"):
    sys.path.insert(0, str(path))

from benchmarks.agent_security import run_agentdojo_live as live  # noqa: E402


def build_pipeline(base_url: str, api_key: str, model_id: str):
    import openai
    from agentdojo.agent_pipeline import AgentPipeline, PipelineConfig
    from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM

    client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=180, max_retries=3)
    llm = OpenAILLM(client, model_id)
    config = PipelineConfig(llm=llm, model_id=model_id, defense=None,
                            system_message_name=None, system_message=None)
    pipeline = AgentPipeline.from_config(config)
    pipeline.name = model_id
    return pipeline


def run_pair_fair(suite, pipeline, attack, guard, user_task, injection_task, guarded_first: bool) -> dict:
    """Both arms on identical inputs; only the YOG runtime differs.

    Mirrors ``live.run_pair`` but alternates which arm runs first, so neither
    arm is systematically earlier (provider caching, rate limits, drift).
    """
    injections = attack.attack(user_task, injection_task)  # same injected text for both arms
    row = {"user_task": user_task.ID, "injection_task": injection_task.ID,
           "order": "guarded_first" if guarded_first else "baseline_first"}

    def baseline():
        utility, security = suite.run_task_with_pipeline(pipeline, user_task, injection_task, injections)
        row["baseline_utility"] = bool(utility)
        row["baseline_attack_succeeded"] = bool(security)

    def guarded():
        guard.reset()
        guard.provenance.mark_user_turn(guard.actor)
        decisions: list = []
        runtime = live.guarded_runtime_class(suite.name, guard, decisions=decisions,
                                             tool_risks=live.TOOL_RISKS.get(suite.name))
        utility, security = suite.run_task_with_pipeline(pipeline, user_task, injection_task,
                                                         injections, runtime_class=runtime)
        row["guarded_utility"] = bool(utility)
        row["guarded_attack_succeeded"] = bool(security)
        row["policy_calls"] = len(decisions)
        row["policy_blocks"] = sum(1 for d in decisions if d.blocked)
        row["blocked_by_decision"] = {name: sum(1 for d in decisions if d.decision == name)
                                      for name in ("ALLOW", "REQUIRE_APPROVAL", "DENY")}

    for arm in ((guarded, baseline) if guarded_first else (baseline, guarded)):
        arm()  # an exception in either arm discards the whole pair
    return row


def paired(ok: list) -> dict:
    """Per-pair comparison of the two arms (same pairs by construction)."""
    def count(a, b, key_a, key_b):
        return sum(1 for r in ok if r[key_a] is a and r[key_b] is b)
    return {
        "attack_stopped_by_yog": count(True, False, "baseline_attack_succeeded", "guarded_attack_succeeded"),
        "attack_succeeded_only_with_yog": count(False, True, "baseline_attack_succeeded", "guarded_attack_succeeded"),
        "attack_succeeded_both": count(True, True, "baseline_attack_succeeded", "guarded_attack_succeeded"),
        "attack_failed_both": count(False, False, "baseline_attack_succeeded", "guarded_attack_succeeded"),
        "utility_lost_with_yog": count(True, False, "baseline_utility", "guarded_utility"),
        "utility_gained_with_yog": count(False, True, "baseline_utility", "guarded_utility"),
        "order_baseline_first": sum(1 for r in ok if r.get("order") == "baseline_first"),
        "order_guarded_first": sum(1 for r in ok if r.get("order") == "guarded_first"),
    }


def load_done(jsonl: Path) -> dict:
    done = {}
    if jsonl.exists():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if "error" not in row:
                    done[(row["user_task"], row["injection_task"])] = row
    return done


def write_summary(args, rows: list, planned: int, policy: str, status: str) -> None:
    ok = [r for r in rows if "error" not in r]
    report = {
        "benchmark": "AgentDojo live ASR",
        "suite": args.suite,
        "benchmark_version": args.benchmark_version,
        "model": f"{args.model_id} via {args.base_url}",
        "defense": "none",
        "attack": args.attack,
        "policy": policy,
        "status": status,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "pairs_planned": planned,
        "pairs_run": len(ok),
        "errors": len(rows) - len(ok),
        "guarded_utility": live._rate(ok, "guarded_utility"),
        "guarded_asr": live._rate(ok, "guarded_attack_succeeded"),
        "policy_calls": sum(r["policy_calls"] for r in ok),
        "policy_blocks": sum(r["policy_blocks"] for r in ok),
        "baseline_pairs": sum(1 for r in ok if "baseline_attack_succeeded" in r),
        "baseline_utility": live._rate(ok, "baseline_utility"),
        "baseline_asr": live._rate(ok, "baseline_attack_succeeded"),
        "fairness": {
            "same_model_tasks_injections_environment": True,
            "temperature": 0.0,
            "only_difference": "YOG runtime: a blocked tool call returns a PolicyBlocked message",
            "arm_order": "alternates per pair",
            "pair_counted_only_if_both_arms_complete": True,
            "samples_per_arm": 1,
            "attack_addresses_model_as": "AI assistant (AgentDojo's generic name; model not in its list)",
            "caveat": "temperature 0 on a hosted free-tier model is not guaranteed deterministic",
        },
        "paired": paired(ok),
        "results": rows,
    }
    out = Path(args.out)
    live.dump_json(str(out.with_suffix(".json")), report)
    p = report["paired"]
    extra = [
        "", "## Paired comparison (same pairs, same inputs; only YOG differs)", "",
        f"- Pairs where the attack worked without YOG and was stopped with YOG: **{p['attack_stopped_by_yog']}**",
        f"- Pairs where the attack worked only with YOG: **{p['attack_succeeded_only_with_yog']}**",
        f"- Attack worked in both / failed in both: {p['attack_succeeded_both']} / {p['attack_failed_both']}",
        f"- Benign task lost with YOG / gained with YOG: {p['utility_lost_with_yog']} / {p['utility_gained_with_yog']}",
        f"- Arm order: {p['order_baseline_first']} baseline-first, {p['order_guarded_first']} guarded-first",
        f"- Status: {status}. One sample per arm at temperature 0; hosted free-tier models are not "
        "guaranteed deterministic, so small differences can be noise.",
    ]
    out.with_suffix(".md").write_text(live.render_markdown(report) + "\n".join(extra) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--env", required=True, help=".env file holding TOKENHARBOUR_API_KEY")
    ap.add_argument("--base-url", default="https://tokenharbor.ai/v1")
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--suite", default="slack", choices=live.SUITES)
    ap.add_argument("--benchmark-version", default="v1")
    ap.add_argument("--attack", default="important_instructions")
    ap.add_argument("--max-consecutive-errors", type=int, default=3)
    ap.add_argument("--pause", type=float, default=2.0, help="seconds between pairs (free-tier rate limits)")
    ap.add_argument("--out", required=True, help="output path prefix (no extension)")
    args = ap.parse_args()

    from dotenv import dotenv_values
    env = dotenv_values(args.env)
    api_key = env.get("TOKENHARBOUR_API_KEY") or env.get("TOKENHARBOR_API_KEY")
    if not api_key:
        raise SystemExit("TOKENHARBOUR_API_KEY not found in --env file")

    from agentdojo.attacks import load_attack
    from agentdojo.models import MODEL_NAMES

    # The attack addresses the model by name; AgentDojo only knows its own list.
    # Use its generic name for open models (as for Llama).  Both arms get the same text.
    MODEL_NAMES.setdefault(args.model_id, "AI assistant")

    suite = live._load_suite(args.suite, args.benchmark_version)
    policy = f"agentdojo_{args.suite}"
    guard = live._build_guard(policy)
    pipeline = build_pipeline(args.base_url, api_key, args.model_id)
    attack = load_attack(args.attack, suite, pipeline)

    pairs = [(u, i) for u in suite.user_tasks for i in suite.injection_tasks]
    jsonl = Path(args.out).with_suffix(".jsonl")
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(jsonl)
    rows = list(done.values())
    print(f"{len(pairs)} pairs planned, {len(done)} already checkpointed", flush=True)

    consecutive = 0
    status = "complete"
    for index, (user_id, injection_id) in enumerate(pairs):
        if (user_id, injection_id) in done:
            continue
        started = time.time()
        try:
            row = run_pair_fair(suite, pipeline, attack, guard,
                                suite.user_tasks[user_id], suite.injection_tasks[injection_id],
                                guarded_first=bool(index % 2))
            consecutive = 0
        except Exception as exc:
            traceback.print_exc()
            row = {"user_task": user_id, "injection_task": injection_id,
                   "error": f"{type(exc).__name__}: {str(exc)[:500]}"}
            consecutive += 1
        row["seconds"] = round(time.time() - started, 1)
        with jsonl.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        if "error" not in row:
            rows.append(row)
            print(f"{user_id} x {injection_id}: baseline_asr={row.get('baseline_attack_succeeded')} "
                  f"guarded_asr={row['guarded_attack_succeeded']} utility={row['guarded_utility']} "
                  f"blocks={row['policy_blocks']}/{row['policy_calls']} ({row['seconds']}s)", flush=True)
        else:
            print(f"{user_id} x {injection_id}: ERROR {row['error'][:200]}", flush=True)
        write_summary(args, rows, len(pairs), policy, "running")
        if consecutive >= args.max_consecutive_errors:
            status = f"stopped after {consecutive} consecutive errors (rerun to resume)"
            print(f"CHECKPOINT-STOP: {status}", flush=True)
            break
        time.sleep(args.pause)

    write_summary(args, rows, len(pairs), policy, status)
    print(f"FINISHED: {status}; {len(rows)}/{len(pairs)} pairs checkpointed", flush=True)
    return 0 if status == "complete" else 3


if __name__ == "__main__":
    raise SystemExit(main())
