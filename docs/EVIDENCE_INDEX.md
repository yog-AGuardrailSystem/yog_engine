# YOG Canonical Evidence Index

Last updated: 2026-12-31 (branch `feat/ci-multios-sanitizer-u12`, based on `70ef07b`).

This is the single canonical index separating **current verified evidence**,
**historical/superseded reports**, **contradictions and resolutions** (from
`docs/UPGRADE_ASSESSMENT.md` section 3.1), and **explicitly unverified items**.
Do not cite a historical snapshot as current status without checking this page.

---

## 1. Current Verified Evidence

| Evidence artifact | Scope | Commit / date | Key result | Where stored |
| --- | --- | --- | --- | --- |
| Windows `verify.py quick` (clean agent-kit) | C tests, 5 oracles, Python platform tests (with VS 2022 + CMake on `PATH`) | `47079be` (2026-12-28) | 11/11 C tests, 5/5 oracles, 1,451 passed, 5 allowed skips, 0 unexpected skips | Local gitignored `evidence/verify-quick-47079bedc9e31fc61484ffacbfe77751da1e68db.json` (not committed; recorded in [`docs/agent/reports/2026-12-28.md`](agent/reports/2026-12-28.md)) |
| Windows `verify.py quick` (docs commit) | Same as above | `fcae651` (2026-12-28) | 11/11 C tests, 5/5 oracles, 1,451 passed, 5 allowed skips, 0 unexpected skips | Local gitignored `evidence/verify-quick-fcae651ef24d89c5f9e61c67385c78efb871a8da.json` (not committed; recorded in [`docs/agent/reports/2026-12-28.md`](agent/reports/2026-12-28.md)) |
| Telemetry unit tests | `OtlpTraceExporter`, queue cap, error swallowing, `Sidecar` span recording | Checked on `a13dc28` | Unit tests present (uses `_FakeEngine` — proves wiring only, not live collector) | [`tests/platform/test_telemetry.py`](../tests/platform/test_telemetry.py) |
| Red-team & soak suites (code + CI definition) | 95 red-team tests, bounded soak (`2000` CI / `20000` nightly), 2 libFuzzer targets (`fuzz_compile`, `fuzz_builtin`) | See CI + [`ROBUSTNESS.md`](ROBUSTNESS.md) | Wired into blocking `robustness` job in `.github/workflows/ci.yml` | [`docs/ROBUSTNESS.md`](ROBUSTNESS.md), `.github/workflows/ci.yml` |
| Claims verification | README "decision contract" claims | `1e06b15` / `6c7f451` (2026-12-07) | 5 verified (with named limits), 1 partial (fact-forging resistance narrowed) | [`docs/CLAIMS_VERIFICATION.md`](CLAIMS_VERIFICATION.md) |
| Pilot gates checklist | Repo-side HTTP/MCP/framework/container/K8s gates | 2026-12-01 (stacked branch era) | G1–G8, G10–G12 repo-side done; G9 (cluster/load), G13 (live model), G14 (external review) open | [`docs/PILOT_GATES.md`](PILOT_GATES.md) |

> **Note on `evidence/`:** `.gitignore` excludes `evidence/`, so JSON outputs
> from `tools/gates/verify.py` are not present inside fresh clones or worktrees
> (including this worktree). Summaries above reflect the records committed in
> [`docs/agent/reports/2026-12-28.md`](agent/reports/2026-12-28.md) and
> [`docs/agent/EXECUTION_PLAN.md`](agent/EXECUTION_PLAN.md).

---

## 2. Historical & Superseded Reports

Treat these as point-in-time records only, **not** as current branch status:

| Document | Why it is historical / superseded | Current pointer |
| --- | --- | --- |
| [`docs/SECURITY_REVIEW_2026-12.md`](SECURITY_REVIEW_2026-12.md) | Incomplete Windows snapshot taken **without `yogc.exe`** (29 passed, 66 skipped red-team; 1,247 passed, 6 failed, 16 skipped, 10 errors platform). Now carries a prominent superseded banner at the top. | Section 1 above + CI runs |
| [`docs/UPGRADE_ASSESSMENT.md`](UPGRADE_ASSESSMENT.md) | Baseline commit `8fa72ec` (`feat/final-presentation-thesis`) is on a divergent branch and is **not** an ancestor of `main` (`ca46b43`) / `chore/agent-kit` (`47079be`). Carries a 2026-12-28 status note. | [`docs/agent/EXECUTION_PLAN.md`](agent/EXECUTION_PLAN.md) |
| [`docs/VERIFICATION_LOG.md`](VERIFICATION_LOG.md) | Snapshot from `1e06b15` (2026-12-07), before `1.0.0` version bump (`yogc` reported `0.2.0-alpha.1`) and before the agent-kit `verify.py` gate. | Section 1 above |
| [`docs/COMPLETION_STATUS.md`](COMPLETION_STATUS.md) | Hand-off log last updated 2026-12-01 for the pre-merge stacked branches. | [`docs/agent/BACKLOG.md`](agent/BACKLOG.md) |
| [`docs/ONE_ZERO_FREEZE_CHECKLIST.md`](ONE_ZERO_FREEZE_CHECKLIST.md) | Freeze snapshot from 2026-12-07; external gates (security review, beta, legal, live eval, tag/publish) remain open. | Section 4 below |
| [`docs/BENCHMARKS.md`](BENCHMARKS.md) | Cross-engine comparison tables predate the first-argument fact index (F9b); live OpenFGA server comparison not run. | Section 4 below (U14) |
| [`docs/AGENT_SECURITY_REPORT.md`](AGENT_SECURITY_REPORT.md) | Offline deterministic interception (2026-11-27); explicitly states it is **not** live LLM ASR. | Section 4 below (U14/#62) |
| [`docs/agent/reports/2026-12-27.md`](agent/reports/2026-12-27.md) | Consolidation audit snapshot; notes `origin/demo/hotfix-friday` red tests and unverified publication items. | [`docs/agent/reports/2026-12-28.md`](agent/reports/2026-12-28.md) |

---

## 3. Known Contradictions & Resolutions (`UPGRADE_ASSESSMENT.md` Section 3.1)

Every bullet in `docs/UPGRADE_ASSESSMENT.md` section 3.1 was checked against the
code on branch `feat/p0-7-evidence-index` (base `a13dc28`):

| # | Contradiction reported in 3.1 | Actual code truth (verified) | Resolution / tracking |
| --- | --- | --- | --- |
| 1 | `docs/OPERATIONS.md` says "Trace export is not implemented", contradicting `CHANGELOG.md` and `yog_platform/telemetry.py`. | `yog_platform/telemetry.py` defines `otlp_traces_payload`, `make_span`, and `OtlpTraceExporter` (line 171), posting to `<endpoint>/v1/traces` with `max_queue=4096`. `yog_platform/sidecar.py` (line 67, lines 87–104) records `yog.check` spans when `trace_exporter` is set. `yog_platform/cli.py` (lines 232–236) wires `OtlpTraceExporter` into `serve --otlp-endpoint`. W3C trace-context propagation is **not** implemented. | **Fixed in P0-7:** [`docs/OPERATIONS.md`](OPERATIONS.md) updated to describe `OtlpTraceExporter` (`/v1/traces`), best-effort queue behavior, and lack of W3C trace-context propagation. |
| 2 | `docs/API_REFERENCE.md` documents `POST /v1/reload`; sidecar serves `POST /v1/policy/reload`. | Confirmed: `yog_platform/sidecar.py` line 280 handles `POST /v1/policy/reload` (matching `docs/INTERFACES.md:127` and `tests/security/red_team/test_sidecar_faults.py:96,105`). `docs/API_REFERENCE.md` line 57 still says `/v1/reload`. | **Cross-referenced — tracked under P0-5** (Workstream C: docs match + route test). Not modified in this P0-7 branch to avoid overlapping Workstream C. |
| 3 | `docs/BETA_PROGRAMME.md` tells users to run `python -m yog_platform audit verify <path>`; CLI has no `audit` command. | Confirmed: `yog_platform/cli.py` has subcommands `fmt`, `analyze`, `test`, `diff`, `compare`, `import-cedar`, `repl`, `lsp`, `bundle`, `serve` — **no `audit` subcommand**. `docs/BETA_PROGRAMME.md` line 16 still references it. | **Cross-referenced — tracked under P0-6** (Workstream C: owner chooses add CLI command with tests vs update docs). Not modified in this P0-7 branch. |
| 4 | `docs/SECURITY_REVIEW_2026-12.md` records 29 passed / 66 skipped / 6 failed / 10 errors without `yogc.exe` and no resolution note. | Confirmed: the file lacked a top-level status banner linking to current runs. | **Fixed in P0-7:** prominent historical/superseded banner added to the top of [`docs/SECURITY_REVIEW_2026-12.md`](SECURITY_REVIEW_2026-12.md) pointing here. |
| 5 | `docs/ROADMAP.md` says OpenTelemetry traces are not implemented in one table row while other docs say they are. | Confirmed in **two** rows of `docs/ROADMAP.md` section 8: `P4-4/P4-5` (line 210) and `F6` (line 217) both stated traces were not implemented. | **Fixed in P0-7:** both rows updated in [`docs/ROADMAP.md`](ROADMAP.md) to match `OtlpTraceExporter` (`/v1/traces`) and note missing W3C context propagation. |
| 6 | Local working tree may contain untracked debug artifacts and a `yog/__init__.py` package shadow. | Verified in this clean worktree: `yog/__init__.py` does **not** exist (`False`). Root clutter files (`hi.py`, `package_1_readme.md`, `demo.yog`, etc.) are tracked on base `a13dc28`. | **Tracked under P0-8:** exact safe-to-remove vs keep inventory drafted in [`docs/agent/P0-8-cleanup-proposal.md`](agent/P0-8-cleanup-proposal.md) for owner approval (no files deleted here). |

### Related Phase 0 Policy Decision (Cross-Reference)

- **P0-9 (WASM CI blocking):** `.github/workflows/ci.yml` line 261 sets
  `continue-on-error: true` on the `wasm` job. Protected path — not edited by
  agents. Exact recommended owner change is recorded in
  [`docs/agent/P0-9-wasm-recommendation.md`](agent/P0-9-wasm-recommendation.md).

---

## 4. Explicitly Unverified Items

Do **not** claim any of the following as verified until fresh evidence is linked:

| Item | Why unverified / current fact | Blocking / next step |
| --- | --- | --- |
| `verify.py full` on Linux, macOS, Windows | Only Windows `verify.py quick` is recorded on `47079be` and `fcae651`. A three-OS `full verification` workflow is now defined, but has not run on this branch. | Push the branch and wait for `full verification` Actions results. Each matrix job uploads its generated `evidence/verify-full-<sha>.json`. |
| Real-engine platform tests on Windows CI | `.github/workflows/ci.yml` line 93 gates `Platform tests against the real engine` with `if: runner.os != 'Windows'`. | Tracked under P0-4. |
| End-to-end skeleton (L7), multi-process fault/load/soak (L8–L9) | `tests/e2e/` does not exist on base `a13dc28`; soak is bounded single-node only (`2000` CI / `20000` nightly). | P0-10 (L7 skeleton) and U13 (24–72 h multi-replica soak/load/fault). |
| Live AgentDojo / U14 (#62) | Local `yog_demo` primary run (`v1.2.2`, `deepseek-v4.1-flash:free`, 949 pairs/arm): guarded utility 831/949 (87.57%) vs unguarded 869/949 (91.57%); raw ASR 18/949 vs 17/949, all 35 hand-reviewed as refusals, so **reviewed ASR is 0/949 in both arms**. Does not demonstrate ASR mitigation and does not close U14/#62. | Needs a positive-control attack with non-zero unguarded reviewed ASR and frozen held-out comparison (Workstream F). |
| Post-index cross-engine benchmarks & live OpenFGA | `docs/BENCHMARKS.md` tables predate F9b; OpenFGA comparison uses a local translator/evaluator, not a live OpenFGA server. | U14 rerun at service boundary. |
| Kubernetes deployment & cluster load test (G9) | Structural YAML test only (`tests/integration/test_kubernetes_manifest.py`); never applied to a real cluster. | Environment-specific pilot run (U4 / G9). |
| Independent external security review & pen test (U11 / G14) | Internal pre-review only; no external reviewer sign-off. | Commission external review after U6–U10. |
| Published packages (PyPI, crates.io, npm, GHCR) | Release workflow exists; packages are unpublished. | U3 / U4 after 1.0 freeze criteria. |
| `integrity.py` Windows parameterized-ID check | Reported 2 false-positive `test disappeared` violations on `test_claude_hook.py` (collected count unchanged: 1455 -> 1455). | Owner tooling issue (see [`docs/agent/EXECUTION_PLAN.md`](agent/EXECUTION_PLAN.md)). |
| WASM CI as a required blocking check | This branch removes `continue-on-error` and the non-blocking job label. The workflow has not run on this change, and repository branch protection is not changed here. | Confirm the `WebAssembly build` run after push; repository administrator must add the renamed check to required status checks if needed. |
| Python CI under `CI=true` with the real engine | This branch wires the job to download the Linux Release engine artifact and sets `YOGC`, `YOG_LIBRARY`, and `YOG_REQUIRE_ENGINE=1`; no Actions run has verified artifact transfer or test results yet. `origin/main@70ef07b` CI run [52924127226](https://github.com/yog-AGuardrailSystem/yog_engine/actions/runs/52924127226) failed Python collection on Linux/macOS because `cryptography` and PyYAML were absent. This branch installs `requirements-test.txt` and pins `cryptography==51.0.1` for the TLS certificate tests. Locally, with Python 3.11.18, a real GCC-built `yogc` and `libyog.so.1.0.0`, the job's `CI=true` test command passed: 1,797 passed, 6 skipped, 2 warnings. Five skips match the gate allowlist; one was `ffmpeg is unavailable` (not an engine test). The log and JUnit report are `evidence/python-ci-b8b49ed.log` and `.xml`. | Confirm the Python job after push. |
| Nightly ASan/UBSan, TSan, and fuzz evidence | `.github/workflows/robustness.yml` now runs ASan/UBSan C tests, all discovered fuzz targets with bounded time, and a separate TSan build; logs, corpora, and crash artifacts upload with `always()`. No run on this branch exists yet. | Wait for the scheduled or manually dispatched `robustness` run; record run URLs and inspect artifacts before claiming a pass. |
| Varun's U5/U6 implementation PRs | No open U5 or U6 PR was found in the repository search. The local `feat/u5-concurrent-evaluation` branch has implementation commits ahead of its remote branch, but there is no PR/acceptance package to review. No U6 implementation branch/PR is present. | BLOCKED until Varun's relevant PRs are opened and their implementation/core dependencies are available. Do not review or alter the local U5 branch as a substitute. |

### Multi-OS full-gate results

No row is marked passed until the corresponding workflow run and JSON artifact
are available. The matrix workflow records commit SHA and platform in each JSON.
The local Linux full-gate attempt at `6a54db04b82e21dcbc039fa0932d62fde9f1b9cc`
exited 1. ABI, sanitized C build/tests (11/11), all five oracles, Python
bindings (15/15), and the integration command (11 passed, 1 skipped) ran. The
gate's Python step exited 1 without leaving its JUnit report; a separate run of
the same suite under `CI=true` with a real local engine passed 1,797 tests with
6 skips and 2 warnings. The local full gate also lacked Cargo and Clang, Docker
socket access was denied, and its integration skip audit flagged the unavailable
Docker daemon. The Python run had five gate-allowed skips and one unavailable
ffmpeg skip. The full-gate failure record is the local, ignored artifact
`evidence/verify-full-6a54db04b82e21dcbc039fa0932d62fde9f1b9cc.json`; the
separate Python log and JUnit report are `evidence/python-ci-b8b49ed.log` and
`evidence/python-ci-b8b49ed.xml`. The full console log is
`evidence/full-gate-local-6a54db04b82e21dcbc039fa0932d62fde9f1b9cc.log`.
This is a failed local run, not Actions evidence.
On the current branch, `python tools/gates/integrity.py --base origin/main`
exited 0 with 0 violations and 1,533 tests collected on each side. Its three
`REVIEW` alerts identify the workflow files above for owner inspection. The
captured output is `evidence/integrity-6a54db0.log`.

| OS | Commit SHA | Test counts | Allowed skips | Unexpected skips | Failures | Workflow URL | Evidence artifact | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Linux (local) | `6a54db0` | C 11/11; 5/5 oracles; bindings 15/15; integration 11 passed / 1 skipped; separate Python CI run 1,797 passed | 5 in separate Python run | ffmpeg unavailable; Docker daemon unavailable | Gate Python step had no JUnit; Cargo/Clang missing; Docker socket denied | None (local) | `evidence/verify-full-6a54db04b82e21dcbc039fa0932d62fde9f1b9cc.json`; console log above | FAILED; Actions NOT VERIFIED |
| macOS | Pending Actions run | Pending | Pending | Pending | Pending | Pending | Pending | NOT VERIFIED |
| Windows | Pending Actions run | Pending | Pending | Pending | Pending | Pending | Pending | NOT VERIFIED |

### Sanitizer and fuzz workflow results

`.github/workflows/robustness.yml` is the nightly/manual workflow. It preserves
per-target logs, mutated seed corpora, and libFuzzer crash reproducers as
artifacts, including when the build or tests fail. ASan/UBSan and TSan run in
separate builds. Results and workflow links are pending the first run on this
branch; the configuration itself is not runtime evidence.
