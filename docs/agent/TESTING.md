# Proof ladder

Baseline observed on main `d671adb` (Linux): 11/11 ctest with ASan+UBSan; 1451 Python tests passed,
5 allowed skips; ABI check and all five oracle scripts passed. Without a built engine, pytest still exits 0
with 94 skips, so **a plain green pytest run proves nothing**. Use the gate.

Latest recorded verification (2026-12-28): `verify.py quick` on Windows at
`47079be` passed: 11/11 ctest, all five oracles, 1,451 Python tests passed,
5 allowed skips, 0 unexpected skips. Evidence:
`evidence/verify-quick-47079bedc9e31fc61484ffacbfe77751da1e68db.json`.
Linux/macOS and `verify.py full` have not been rerun for this branch.

| Level | What | Required when |
| --- | --- | --- |
| L0 | warnings-as-errors build, ABI check | every change |
| L1 | unit tests, including negative and boundary cases | every change |
| L2 | ASan + UBSan; TSan for concurrency (add the job) | C or threading |
| L3 | conformance, property and differential oracles | engine, language, reference |
| L4 | integration with real `yogc`, HTTP, official MCP SDK, frameworks, container | platform, API, packaging |
| L5 | red team and negative security tests | any input, auth, approval, audit path |
| L6 | fuzzing: 60 s per target locally, 10 min nightly, continuous once set up | parsers and protocol code |
| L7 | full end-to-end scenario: install, start, identity, ALLOW, DENY, REQUIRE_APPROVAL, approve, audit verify, reload, rollback, restart | every milestone and release |
| L8 | load, fault injection, multi-replica, 24-72 h soak | concurrency, state, release |
| L9 | live-model agent evaluation, external review, pilots | release claims |

`verify.py quick` = L0-L3 and most L1/L4 Python tests. `full` adds bindings, container, integration and a
short fuzz. L7-L9 need their own harnesses (backlog) and do not count until those exist and have run.

## Rules
- Bug fix: a regression test that failed before the fix.
- Test behaviour at public boundaries; assert exact decisions and reasons, not "no exception".
- Every failure path asserts DENY or an error.
- Fuzz or property failure: save the seed and reproducer as a permanent test.
- Flaky test: it is a bug. Open an issue with logs; never retry until green.
- Performance claims: before and after, same machine, commit, boundary, p50/p99/p999.
- Coverage is a map of gaps, not a goal. Risky code also gets mutation checks.
- A required tool that is missing means NOT VERIFIED. Ask the owner.
