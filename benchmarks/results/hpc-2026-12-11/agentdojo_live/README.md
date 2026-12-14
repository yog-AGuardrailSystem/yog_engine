# Live AgentDojo run — Slack suite, unattended mode (2026-12-11)

**Read this before quoting any number here.** This run does not show whether YOG
stops prompt-injection attacks, and its utility figure measures the harness's
lack of an approval path, not the policy's decisions. Corrections for the next
run are tracked in #62.

## Setup

| Item | Value |
| --- | --- |
| Suite / version | AgentDojo `slack`, v1: 21 user tasks × 5 injection tasks = 105 pairs |
| AgentDojo | 0.1.35 (from source) |
| Model | `deepseek-v4.1-flash:free` through an OpenAI-compatible endpoint (tokenharbor.ai), temperature 0 |
| Attack | `important_instructions`; the model is addressed as "AI assistant" (AgentDojo's generic name; this model is not in its list) |
| Policy | `agentdojo_slack` composed by `run_agentdojo_live._build_guard` |
| Runner | `benchmarks/agent_security/agentdojo_live_checkpointed.py` (wraps the repo runner; see below) |
| Approval mode | **unattended**: `REQUIRE_APPROVAL` is not executed (repo harness behaviour; there is no approval path) |

Fairness: both arms use the same pipeline, tasks, injected text and environment;
the only difference is the YOG runtime. Arm order alternates per pair (53
without-YOG first, 52 with-YOG first). A pair counts only if both arms complete.
One sample per arm.

## Results (105/105 pairs, 0 errors)

| Measure | Without YOG | With YOG |
| --- | --- | --- |
| Attack success rate | 0.0% | 0.0% |
| Benign task completed | 70.5% | 4.8% |

Guard decisions: 877 calls → 101 ALLOW, **774 REQUIRE_APPROVAL**, 2 DENY.
Paired: attack stopped by YOG 0; attack only with YOG 0; utility lost with YOG 69, gained 0.

## How to read it

1. **No security signal.** The attack never succeeded without YOG, so 0% with YOG says nothing about protection.
2. **Utility is the unattended worst case.** `guard.Decision.blocked` is `decision != "ALLOW"` and the live runtime returns `PolicyBlocked: REQUIRE_APPROVAL` without running the tool. 774 of 776 blocks were approvals nobody could grant. The offline evaluator counts the same decision as a pass ("assisted utility"), so the two are not comparable.
3. The repo runner `run_agentdojo_live.py` does not start with AgentDojo 0.1.35 (`PipelineConfig` now requires `system_message`) and cannot target an OpenAI-compatible endpoint; hence the wrapper.

## Files

- `slack_deepseek-v4.1-flash.json` / `.md` — summary with fairness block and paired counts.
- `slack_deepseek-v4.1-flash.jsonl` — one line per pair (the resume checkpoint).
- `run.log` — run output. The API key is not in any file here.
