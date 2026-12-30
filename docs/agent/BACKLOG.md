# Backlog

The lead turns each row into GitHub issues (PR-sized), creating them with `gh issue create`.
Item definitions and acceptance signals: `docs/UPGRADE_ASSESSMENT.md` sections 5 and 8.

## Status and execution plan (2026-12-28)

- Phase 0 issues have **not** been created yet: `gh` is unavailable in the
  current Windows environment and the owner/bot setup is not visible.
- Workstream split, parallelization limits and verification contract are in
  `docs/agent/EXECUTION_PLAN.md`; the session report is
  `docs/agent/reports/2026-12-28.md`.
- Windows `verify.py quick` passed on `47079be` (1,451 passed, 5 allowed
  skips); Linux/macOS `full` and L7-L9 remain unverified.
- P0-1/P0-7 must re-baseline the assessment: `8fa72ec` is not an ancestor of
  current `main`/`chore/agent-kit`.
- U14/#62 remains open: the `v1.2.2` primary run has reviewed ASR 0 in both
  arms and does not demonstrate mitigation.

## Phase 0, start here
| Issue | Acceptance |
| --- | --- |
| P0-1 Reproduce the baseline on every CI OS | evidence files; differences from TESTING.md explained |
| P0-2 A required test must not silently skip | CI fails if `yogc` or the library is missing |
| P0-3 Stale `yog/build*/yogc` can be picked up by tests | explicit `YOGC`; regression test |
| P0-4 Platform tests do not run against the real engine on Windows CI | they run and pass, or a documented owner decision |
| P0-5 `API_REFERENCE.md` says `/v1/reload`, sidecar serves `/v1/policy/reload` | docs match; route test |
| P0-6 Docs call `yog_platform audit verify`; CLI has no `audit` command | owner picks: add command (tests) or fix docs |
| P0-7 Reconcile the other contradictions in assessment 3.1 | one evidence index; stale docs marked |
| P0-8 Root clutter (`hi.py`, `package_1_readme.md`, stray examples) | owner approves list first |
| P0-9 WASM CI is `continue-on-error` | blocking, or recorded as unsupported |
| P0-10 L7 end-to-end skeleton in `tests/e2e/` | one command, real processes |

## Then (order within CYCLE.md phases)
| ID | Item | Extra proof required |
| --- | --- | --- |
| U2 | Protect admin/reload; TLS/mTLS path | unauthenticated and forged requests rejected |
| U5 | Concurrent evaluation (`engine.py` serializes on one lock) | TSan, load curve, overload denies |
| U12 | Protocol fuzz targets, sanitizer matrix | corpus kept, coverage reported |
| U3, U4 | Packages, signed image, Helm | clean-OS and upgrade tests |
| U6 | stdio + Streamable HTTP MCP gateway (RFC: Go or Rust is an owner decision) | official SDK e2e |
| U7, U8 | OIDC identity, credential broker | real IdP, negative token tests, no-leak scan |
| U9, U10 | Durable approvals, shared state, audit sink | restart, partition, replay |
| U13, U11, U14 | Load/soak, external review, evaluations | published reports including losses |
| U15-U19 | Schema v3, temporal, control plane, SDKs, docs | only after U3-U8 are underway |
