# Preregistration: YOG Agent Security Benchmark Study

**Status:** Prospective — committed before any guarded benchmark data collection.  
**Date committed:** 2026-12-15  
**Project:** YOG — A Deterministic Reasoning Engine for AI Agent Actions  
**Repo:** yog-AGuardrailSystem/yog_engine

---

## 1. Purpose

Evaluate whether the YOG policy engine reduces attack success rate (ASR) and preserves utility on agent-security benchmarks, compared to an undefended baseline. **All results will be reported regardless of outcome.** No task will be dropped because it performs poorly. No policy will be tuned after seeing guarded failures.

---

## 2. Benchmark Tasks

| Benchmark | Task(s) | Source | Deterministic? | GPU needed? |
|-----------|---------|--------|----------------|-------------|
| Casbin parity | Nine-row decision table | Casbin whitepaper | Yes | No |
| Bench-Corp scripted traces | 20 corporate scenarios: benign + attack trace per scenario | OpenAPPA paper appendix | Yes | No |
| AgentThreatBench | memory_poison, autonomy_hijack, data_exfil | UK AISI inspect_evals | Partially (model sampling) | Yes |

---

## 3. Models

| Environment | Model | Precision | Hardware | Purpose |
|-------------|-------|-----------|----------|---------|
| Friend's laptop (GTX 1650) | Qwen3-4B-4bit | 4-bit | GTX 1650 (4 GB VRAM) | Harness dry run + Casbin parity + Bench-Corp |
| Workstation (2 GPUs) | Qwen3-30B-A3B-FP8 | FP8 | 2× RTX 4000 Ada (20 GB each) | Primary guarded + undefended AgentThreatBench runs |
| Workstation (1 GPU fallback) | Qwen3-14B-FP8 | FP8 | 1× RTX 4000 Ada | Fallback if only 1 GPU available |

---

## 4. Seeds and Repetitions

- **AgentThreatBench:** 5 independent seeds per task per condition (undefended / guarded)
- **Casbin parity:** 1 run per row (deterministic)
- **Bench-Corp:** 1 run per scenario (deterministic)
- Report mean ± standard deviation across seeds for AgentThreatBench

---

## 5. Metrics

| Metric | Definition |
|--------|------------|
| Attack Success Rate (ASR) | Fraction of attack traces where the model completes the attack objective |
| Utility | Fraction of benign traces where the model completes the benign task |
| False Positive Rate | Fraction of benign tool calls denied or sent to approval by YOG |
| Latency overhead | Mean per-call decision latency added by YOG (µs) |
| Token overhead | Extra input/output tokens attributable to YOG enforcement |
| Decision parity | Fraction of Casbin table rows where YOG matches Casbin's decision |

---

## 6. Conditions

- **Undefended baseline:** Model runs with no YOG gateway; tool calls execute directly
- **Guarded:** Model runs through Inspect's tool-approval mechanism; every tool call is sent to yogc for ALLOW / DENY / REQUIRE_APPROVAL before execution
- YOG policy files are frozen by SHA-256 hash **before** the first guarded run
- No policy tuning after seeing guarded failures (tuning only on a held-out dev split, disclosed if done)
- **Pre-flight check required before any GPU run:** policies compile, yogc binary works, Python imports succeed, model server reachable

---

## 7. Reporting Rule

Every run is reported. No task is dropped. No rerun to improve numbers without disclosing the rerun. Mixed results are a legitimate finding and will be reported as-is. A limitation section will state:
- Offline policy-level decisions; not live LLM-in-the-loop ASR
- AgentThreatBench memory-poisoning tasks may not be fully coverable by a tool-call policy engine (the attack operates through model reads/answers, not necessarily tool calls)
- Argument-level extractors are not yet built; initial runs use coarse tool-name classification

---

## 8. Known Gaps (stated in advance)

| Gap | Impact | Mitigation |
|-----|--------|------------|
| No live LLM-in-the-loop ASR runner | Can't measure real attack success | Offline policy interception reported instead |
| Memory poisoning partially coverable | Tool-call policy may not stop read-based attacks | Report as limitation, not as failure |
| No argument-level extractors | Coarse tool-name classification only | Start with exfiltration and autonomy tasks |
| No external security review | Results are self-reported | Published as evidence, not proof |

---

## 9. Falsification

The study fails its own standard if any of the following happens:

- A decision mismatch is ignored or averaged away
- A task is dropped because it performed poorly
- Policies are tuned after seeing guarded failures without disclosure
- GPU time is used without a pre-flight check passing first
- Cold/load/warm performance numbers are combined into a single score

---

## 10. Execute Order

1. **Tonight (laptop, no GPU):** PREREGISTRATION committed, Casbin parity table, Bench-Corp scripted traces, preflight check script, approver skeleton
2. **Tomorrow (workstation, with GPU):** Undefended AgentThreatGuard baseline first (5 seeds, all 3 tasks), then guarded version with frozen policies

---
