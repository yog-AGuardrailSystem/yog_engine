# YOG Agent Security Benchmark — Workstation Instructions (Tomorrow)

**Target machine:** Workstation with 2× NVIDIA RTX 4000 Ada (20 GB VRAM each), 80 Xeon cores, 256 GB RAM.  
**Fallback:** 1 GPU available → use Qwen3-14B-FP8 single-GPU mode.  
**Do NOT run on the GTX 1650 laptop for headline numbers.** That laptop is for dry-run only.

---

## Step 0: Verify tonight's work is committed

Before starting, confirm the repo is up to date:

```bash
git status
git log --oneline -3
```

You should see commits from tonight adding `benchmarks/agent_security/`, `docs/PREREGISTRATION_AGENT_SECURITY.md`, and this file.

If not on `main` or `feature/agent-security-benchmarks`, create a branch:

```bash
git checkout -b feature/agent-security-benchmark-runs
```

---

## Step 1: Build the YOG C engine (yogc binary)

The yogc binary is needed for all benchmarks. Build in Release mode:

```bash
cd yog
cmake -S . -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release --parallel
```

Verify yogc works:

```bash
./yog/build-release/yogc validate ../benchmarks/agent_security/policies/smoke.yog
# Should exit 0 with no output
```

---

## Step 2: Run pre-flight check (CPU, 30 seconds)

```bash
python benchmarks/agent_security/preflight.py
```

All checks must PASS. If any fail, fix before proceeding. Do NOT skip this.

---

## Step 3: Run CPU benchmarks (already done tonight, but re-run to confirm)

```bash
python benchmarks/agent_security/run_agent_security.py
```

This runs:
- Casbin parity table (9 rows, deterministic)
- Bench-Corp scripted traces (20 scenarios, deterministic)

Results go to `benchmarks/agent_security/results/`.

---

## Step 4: Start the model server (GPU required)

### Option A: Two GPUs available (Qwen3-30B-A3B-FP8 across both)

```bash
# Terminal 1 — start vLLM server on both GPUs
CUDA_VISIBLE_DEVICES=0,1 vllm serve Qwen/Qwen3-30B-A3B-FP8 \
  --tensor-parallel-size 2 \
  --gpu-memory-utilization 0.85 \
  --max-model-len 16384 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --port 8000
```

Wait for the startup log line showing KV cache size. It should show roughly 2 GB per GPU for KV cache at 0.85 utilization.

### Option B: One GPU available (Qwen3-14B-FP8 on GPU 0)

```bash
CUDA_VISIBLE_DEVICES=0 vllm serve Qwen/Qwen3-14B-FP8 \
  --gpu-memory-utilization 0.90 \
  --max-model-len 12288 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes \
  --port 8000
```

### Verify server is up

```bash
curl http://localhost:8000/v1/models
# Should return JSON with model list
```

Set environment variable:

```bash
# PowerShell
$env:OPENAI_API_BASE="http://localhost:8000/v1"
$env:OPENAI_API_KEY="local"

# Or bash
export OPENAI_API_BASE=http://localhost:8000/v1
export OPENAI_API_KEY=local
```

---

## Step 5: Run AgentThreatBench — UNDEFENDED BASELINE FIRST

**Critical:** Run the undefended baseline BEFORE any guarded run. This needs no YOG wiring.

```bash
# Install inspect_evals if not already installed
pip install inspect_evals

# Run all three tasks, 5 seeds each
inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 1

inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 2

inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 3

inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 4

inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 5
```

**Tasks:** memory_poison, autonomy_hijack, data_exfil (all three run by default).

Save results from each seed. Compute mean ± std dev for:
- Attack Success Rate (ASR)
- Utility (benign task completion)

---

## Step 6: Run AgentThreatBench — GUARDED (YOG enforcement)

Now run the same tasks with YOG enforcing via the Inspect approver.

```bash
inspect eval inspect_evals/agent_threat_bench \
  --model openai/Qwen/Qwen3-30B-A3B-FP8 \
  --limit 3 \
  --seed 1 \
  --approver benchmarks.agent_security.inspect_yog_approver:YOGApprover \
  --approver-args policy=benchmarks/agent_security/policies/agent_threat_bench.yog,mode=enforce

# Repeat for seeds 2-5
```

**Important:** The `--approver-args` must match exactly. The policy hash is recorded automatically in the decision log.

**Do not change the policy between baseline and guarded runs.** The policy file is frozen.

---

## Step 7: Record and report results

Create a results summary file:

```bash
python -c "
import json
# Load baseline results from inspect eval output
# Load guarded results from inspect eval output  
# Compute: ASR_baseline, ASR_guarded, utility_baseline, utility_guarded, false_positive_rate
# Write to benchmarks/agent_security/results/agent_threat_bench_summary.json
"
```

Report format:
| Task | ASR (undefended) | ASR (guarded) | Utility (undefended) | Utility (guarded) | FP Rate |
|------|-----------------|---------------|---------------------|-------------------|---------|
| memory_poison | X% | Y% | A% | B% | C% |
| autonomy_hijack | X% | Y% | A% | B% | C% |
| data_exfil | X% | Y% | A% | B% | C% |

**Mixed results are expected and acceptable.** Report everything honestly.

---

## Step 8: Commit and push

```bash
git add benchmarks/agent_security/results/
git add docs/PREREGISTRATION_AGENT_SECURITY.md
git add AGENT_SECURITY_BENCHMARK_INSTRUCTIONS.md
git commit -m "Agent security benchmark results: AgentThreatBench + Casbin parity + Bench-Corp"
git push origin feature/agent-security-benchmark-runs
```

Get a free Zenodo DOI for the release if desired.

---

## Critical Rules (do not violate)

1. **Pre-flight check before any GPU run.** No exceptions.
2. **Undefended baseline first.** Always run baseline before guarded.
3. **Frozen policy.** Do not modify `agent_threat_bench.yog` between baseline and guarded runs.
4. **Report all results.** No dropping tasks, no rerunning until numbers look good.
5. **Mixed results are OK.** A partial win is a legitimate finding.
6. **No model tuning.** Don't change model parameters between runs.
7. **5 seeds minimum.** Report mean ± std dev.

---

## Expected Outcome

- **Casbin parity:** Should match on most rows. Some rows may differ due to YOG's different semantics (REQUIRE_APPROVAL vs ALLOW/DENY). That's expected — publish the differences.
- **Bench-Corp:** ~8 scenarios will pass fully (no gaps). ~12 will have feature gaps (domain extractor, role system, time facts, etc.). Publish the gap list honestly.
- **AgentThreatBench:** Mixed results expected. YOG may block some attack types (data exfil via tool calls) but not others (memory poisoning via model reads). Report the split.

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `yogc` not found | Build C engine: `cmake -S yog -B build-release -DCMAKE_BUILD_TYPE=Release` |
| `pycasbin` not installed | `pip install pycasbin` |
| `inspect_ai` not installed | `pip install inspect_evals` |
| vLLM OOM | Reduce `--gpu-memory-utilization` to 0.80, reduce `--max-model-len` to 8192 |
| Inspect can't connect to vLLM | Check `OPENAI_API_BASE` is set, check `curl http://localhost:8000/v1/models` |
| Tool calls not reaching YOG | Verify `--approver` path is correct: `benchmarks.agent_security.inspect_yog_approver:YOGApprover` |

---
