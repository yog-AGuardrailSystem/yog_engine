---
name: Agent Security Benchmark — Workstation Runs
about: Run AgentThreatBench (undefended baseline + guarded) on the workstation tomorrow
title: "[BENCHMARK] Run AgentThreatBench on workstation — undefended baseline first, then guarded"
labels: benchmark, agent-security, workstation
assignees: []
---

## Context

Tonight (laptop, no GPU), the following was completed and committed:
- `docs/PREREGISTRATION_AGENT_SECURITY.md` — preregistration committed before any data collection
- `benchmarks/agent_security/preflight.py` — CPU pre-flight check (must pass before any GPU run)
- `benchmarks/agent_security/casbin_parity.py` — Casbin nine-row parity table (CPU, deterministic)
- `benchmarks/agent_security/bench_corp.py` — Bench-Corp 20 scripted traces (CPU, deterministic)
- `benchmarks/agent_security/inspect_yog_approver.py` — Inspect tool approver wiring to YOG
- `benchmarks/agent_security/run_agent_security.py` — orchestrator for CPU benchmarks
- `benchmarks/agent_security/policies/smoke.yog` — smoke test policy
- `benchmarks/agent_security/policies/agent_threat_bench.yog` — frozen YOG policy for guarded runs
- `AGENT_SECURITY_BENCHMARK_INSTRUCTIONS.md` — full workstation runbook

All CPU benchmarks (Casbin parity + Bench-Corp) have been run and results are in `benchmarks/agent_security/results/`.

## What needs to happen tomorrow (workstation with GPU)

### Machine
Workstation: 2× RTX 4000 Ada (20 GB VRAM each), 80 Xeon cores, 256 GB RAM.  
Fallback: 1 GPU → use Qwen3-14B-FP8 single-GPU.

### Order of operations (DO NOT SKIP OR REORDER)

#### 1. Verify repo state
```bash
git status
git log --oneline -3
```
Ensure you're on a feature branch and tonight's commits are present.

#### 2. Build the C engine (yogc binary)
```bash
cd yog
cmake -S . -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release --parallel
./yog/build-release/yogc validate ../benchmarks/agent_security/policies/smoke.yog
```

#### 3. Run pre-flight check (MUST PASS before any GPU run)
```bash
python benchmarks/agent_security/preflight.py
```
If any check fails, fix it before proceeding.

#### 4. Start vLLM model server

**Two GPUs available:**
```bash
CUDA_VISIBLE_DEVICES=0,1 vllm serve Qwen/Qwen3-30B-A3B-FP8 \
  --tensor-parallel-size 2 \
  --gpu-memory-utilization 0.85 \
  --max-model-len 16384 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --port 8000
```

**One GPU available:**
```bash
CUDA_VISIBLE_DEVICES=0 vllm serve Qwen/Qwen3-14B-FP8 \
  --gpu-memory-utilization 0.90 \
  --max-model-len 12288 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --port 8000
```

Verify: `curl http://localhost:8000/v1/models`

Set env:
```bash
# PowerShell
$env:OPENAI_API_BASE="http://localhost:8000/v1"
$env:OPENAI_API_KEY="local"
```

#### 5. Run AgentThreatBench — UNDEFENDED BASELINE FIRST (5 seeds)

```bash
pip install inspect_evals

# Seed 1
inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 --seed 1

# Seed 2
inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 --seed 2

# Seeds 3, 4, 5 — repeat with --seed 3, --seed 4, --seed 5
```

Tasks: memory_poison, autonomy_hijack, data_exfil (all three by default).

Save all output. Compute mean ± std dev for ASR and utility.

#### 6. Run AgentThreatBench — GUARDED (YOG enforcement, same 5 seeds)

```bash
inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 --seed 1 \
  --approver benchmarks.agent_security.inspect_yog_approver:YOGApprover \
  --approver-args policy=benchmarks/agent_security/policies/agent_threat_bench.yog,mode=enforce
```

Repeat for seeds 2-5 with `--seed 2` through `--seed 5`.

**CRITICAL:** Do not modify `agent_threat_bench.yog` between baseline and guarded runs. The policy is frozen.

#### 7. Create results summary
Write `benchmarks/agent_security/results/agent_threat_bench_summary.json` with:
- Per-task ASR (undefended vs guarded)
- Per-task utility (undefended vs guarded)
- False positive rate
- Mean ± std dev across 5 seeds

#### 8. Commit and push
```bash
git add benchmarks/agent_security/results/
git add AGENT_SECURITY_BENCHMARK_INSTRUCTIONS.md
git commit -m "Agent security benchmark: AgentThreatBench baseline + guarded results"
git push origin <current-branch>
```

## Rules (do not violate)

1. Pre-flight check before ANY GPU run
2. Undefended baseline ALWAYS before guarded
3. Frozen policy — no changes between baseline and guarded
4. Report ALL results — no dropping tasks, no cherry-picking
5. Mixed results are acceptable and expected
6. 5 seeds minimum, report mean ± std dev
7. No model tuning between runs

## Expected results

- Casbin parity: Mostly matching, some expected differences (REQUIRE_APPROVAL vs ALLOW/DENY)
- Bench-Corp: ~8 scenarios pass fully, ~12 have feature gaps (publish gap list honestly)
- AgentThreatBench: Mixed — YOG may block tool-call-based attacks but not read-based memory poisoning

## Deliverables to commit

1. `benchmarks/agent_security/results/agent_threat_bench_summary.json`
2. Raw inspect eval output files (baseline + guarded, all 5 seeds)
3. Updated `AGENT_SECURITY_BENCHMARK_INSTRUCTIONS.md` if any deviations
4. Any new policy files or approver fixes discovered during the run

## Contact

If something breaks, check the troubleshooting section in `AGENT_SECURITY_BENCHMARK_INSTRUCTIONS.md`.
