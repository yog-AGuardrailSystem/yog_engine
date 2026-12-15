<!--
Title format: "<area>: <what changed>"  e.g. "sql extractor: pass golden tests"
Keep the type sections that apply and delete the rest.
-->

## What changed

<!-- 2-5 lines. What changed and why. Link the issue or spec section if there is one. -->

## How it was tested

<!-- Paste the REAL command output below. "Tested locally" without output is not a test. -->

```text
(paste command output here)
```

## Type of change

- [ ] Engine / language (`yog/src`, `yog/include`, `docs/SPEC*`)
- [ ] C tests (`yog/tests/`, property-based oracle)
- [ ] CI / infra / server (`.github`, fuzz, benchmarks, `server/`)
- [ ] Extractor (`integrations/extractors/*`)
- [ ] Docs / examples (`docs/`, `examples/`)

## Checklist — every PR

- [ ] Branch is `feature/*` and this PR targets `main`
- [ ] Only files in my owned paths changed (checked the **Files changed** tab)
- [ ] CI is green on Windows, Linux and macOS
- [ ] No secrets, tokens, `.env` files, build artifacts or stray files
- [ ] Description says what changed and how it was tested, with real command output
- [ ] Docs updated if behaviour changed

## Extra checks — engine PRs

- [ ] Spec text exists first and this PR links it
- [ ] Conformance cases in `cases.json` were written by someone other than the implementer, where possible
- [ ] Property and fuzz tests extended for the new behaviour
- [ ] ASan/UBSan clean, no new compiler warnings
- [ ] **Fail-closed preserved:** every error path yields DENY; no path returns ALLOW on error
- [ ] Resource limits respected; cleanup (free) happens on all failure paths
- [ ] Benchmark delta recorded if performance-relevant
- [ ] Any ABI/API or trace-schema change is flagged in the description

## Extra checks — extractor PRs

- [ ] Output matches `tests/golden/README.md` exactly (predicate names, quoting, ordering)
- [ ] Golden tests pass: `python -m pytest tests/golden -q` (output pasted above)
- [ ] Injection, fail-closed and determinism cases present and passing
- [ ] Every boolean fact is always emitted (both `true` and `false`)
- [ ] No `eval`, `exec`, network or file access in extractor code

## Extra checks — docs / examples PRs

- [ ] Every command in the change was re-run by the reviewer and works
- [ ] Example policies pass `yogc validate`, with one ALLOW and one DENY check matching the header comment
- [ ] No invented behaviour — every claim checked against `docs/COMPILER.md`

## Extra checks — CI / infra PRs

- [ ] No secrets echoed in logs; third-party actions pinned to commit SHAs
- [ ] Workflows behave safely on PRs from forks (no secrets exposed)

## Reviewer notes

- One approval for most PRs; **two approvals** for `yog/src/`, `yog/include/`, `docs/SPEC*`, the C API or the trace schema.
- Never approve your own PR.
- Squash-merge with a clear title.
