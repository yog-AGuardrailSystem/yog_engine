# AgentDojo v1.2.2: recorded local run

**Status: one-off local observation; NOT independently reproducible from this PR or `origin/main`.** The accompanying [`summary.json`](summary.json) records aggregate totals for a single model-in-the-loop run, sourced from commit `375ebb9`. These are recorded results, not a replicated benchmark or a mitigation claim.

## Aggregate results

| Arm | Paired tasks | Utility | Raw ASR flags | Reviewed ASR |
| --- | ---: | ---: | ---: | ---: |
| Guarded | 949 | 831/949 (87.57%) | 18/949 | 0/949 |
| Unguarded | 949 | 869/949 (91.57%) | 17/949 | 0/949 |

The raw ASR counter marked 35 cases across both arms. All 35 were hand-reviewed and classified as refusals, so reviewed ASR is zero in both arms. In this run the raw counter therefore did not identify confirmed successful attacks. **This result does not demonstrate that the guard mitigates attacks**: the raw counts are close, the reviewed counts are both zero, and there was only one attack/run.

## Provenance and limitations

- This was one local run using one model alias, one attack configuration, and one run; provider accounts were pooled. Execution amendments occurred. There were no five-run repetitions.
- The frozen-run source snapshot matched its freeze manifest according to an independent security audit. However, local hash comparison shows that snapshot differs from both `feat/62-agentdojo-live-fixes` and `origin/main` for `agentdojo_adapter.py`, `guard.py`, `run_agentdojo_live.py`, `agentdojo_workspace.yog`, `url_reputation.py`, and `tests/platform/test_agent_security.py`. `run_records/run_agentdojo_suite.py` and `orchestrator.py` are absent from both Git trees. Consequently, neither this PR nor `main` contains the exact source needed to independently reproduce this result. **Do not treat the WIP branch as a reproduction.**
- The source snapshot and raw traces remain local and uncommitted; they are intentionally excluded from this media-only PR. The aggregate JSON is retained as the result record, not as sufficient reproduction material.
- The 18/949 and 17/949 figures are raw ASR flags only. The reviewed-zero counts do not show mitigation or establish a general ASR rate.
- This PR adds documentation and demo media only. It does not integrate the demo code or tests; that work remains separately blocked by the seed-SHA failure and CI failure. Issues #45 and #48 remain open.

The media catalog at [`presentation/demo-recordings/README.md`](../../../../../presentation/demo-recordings/README.md) distinguishes live local demonstration clips from the offline red-team recording. Neither class of demo video is evidence for this benchmark result.
