# HPC lab run — 2026-12-11 (progress on #53, A3-2)

Single-node run on a lab workstation. **Not a cluster run and not a many-core
scaling study**: every timing below is from one pinned core. Numbers describe
this node only and must not be generalised beyond it.

## Node and toolchain (measured on the node)

| Item | Value |
| --- | --- |
| CPU | 2 × Intel Xeon Gold 6248 @ 2.50 GHz, 80 logical CPUs |
| Memory | 125 GiB visible to the OS (the lab's configuration sheet says 256 GB; the measured value is used) |
| Kernel | Linux 6.8.0-138-generic (x86_64) |
| Compiler | clang 23.1.7 (conda-forge); Go 1.27.5; Cargo 1.100.1; Python 3.11.18 |
| Base commit | `c68b262f29d5fd8e162dee1be51959a244df224a` |
| Corpus | `benchmarks/gen_corpus.py` / `gen_requests.py` output; SHA-256 in `corpus_sha256.txt` |

Build flags: Debug + `-DYOG_SANITIZE=ON` (ASan + UBSan) for tests; Release for
benchmarks; fuzzing with `-DYOG_FUZZ=ON -DYOG_SANITIZE=ON
-DCMAKE_C_FLAGS=-fsanitize=fuzzer-no-link` (see "Fuzz build finding").

## Results

| Suite | Result |
| --- | --- |
| C tests (`ctest`, sanitizers) | 11/11 before and after the fix |
| Conformance | 38 authorization + 21 query + 10 compile cases pass |
| Property oracle | 1,600/1,600 decisions match (80 policies, seed 20261112) |
| Differential | 2,393 comparisons agree; exhaustive small models 39,384/39,384 |
| Repository `tests/` | 1,429 passed, 1 skipped (Docker sidecar: no Docker access on the node) |
| Python / Rust bindings | 14 / 15 passed |
| AI guardrail demo | 18/18 scenarios |
| Cross-engine comparison (same node, requests, commit) | `comparison.md`, `boundaries.md`, `equivalence.md`, `validation.md` |
| OpenFGA, local evaluator (`stress_bench.py`) | 900 checked, 0 mismatches (`stress.md`) |
| **OpenFGA, live server** (`benchmarks/openfga_live_check.py`) | **898/900** — see below (`openfga_live.md`) |

OPA `check` and Cedar `validate` show "not run" in `validation.md`: those CLIs
were not installed on the node. Equivalence used the OPA Go SDK and Cedar Rust SDK.

## Fuzzing

| Run | Harness | Build | Duration | Result |
| --- | --- | --- | --- | --- |
| run0 | `fuzz_compile` × 8 | as configured by `YOG_FUZZ` | ~5 min, stopped | coverage stuck at 10 — library not instrumented |
| run1 | `fuzz_compile` × 8 | library instrumented | ~35 min | **8 leak reports, one bug** (below); each instance stops on a leak |
| run2 | `fuzz_compile` × 8, `-detect_leaks=0` | fixed | 2 h, completed | 0 crashes; 232,349,375 execs; cov 1,539 |
| run2 | `fuzz_builtin` × 8 | fixed | 2 h, completed | 0 crashes; 619,241,820 execs; cov 416 |

Per-instance log summaries are in `fuzz/`; the inputs that triggered the leak are
in `fuzz/leak_inputs/`.

### Bug found and fixed: leak in `check_clause` (`yog/src/sema/sema.c`)

A rule whose head contains `_` and whose body binds a variable (for example
`rule odd(X, _): role(X, admin)`) is rejected, but the error path returned
without freeing the set of body-bound variables: 128 bytes per rejected policy.
The out-of-memory path above it had the same omission. Fix: `var_set_free(&bound)`
before both `goto done`. Regression test:
`test_wildcard_in_rule_head_with_bound_body_is_rejected` in
`yog/tests/sema/test_sema.c` fails under LeakSanitizer without the fix and passes
with it. The existing wildcard test did not catch it because its body binds no
variable.

### Fuzz build finding (not changed in this commit)

`YOG_FUZZ` adds `-fsanitize=fuzzer` only to the harness targets, so the engine
libraries get no coverage instrumentation and libFuzzer runs blind (run0). Until
`yog/CMakeLists.txt` instruments the libraries, configure with
`-DCMAKE_C_FLAGS=-fsanitize=fuzzer-no-link`.

## OpenFGA live-server finding

Against a real OpenFGA server (built from source, in-memory datastore), 2 of 900
requests differ: admin `u0000` → `r_secret`, YOG ALLOW, OpenFGA DENY. The
translation grants admins access only through a per-resource `system` tuple,
written only for resources owned by a team or marked public; `r_secret` has none.
`OpenFGALocalEvaluator` treats admins as global and ignores that tuple, so
`stress_bench.py` reports 0 mismatches. The adapter is unchanged; modelling a
global admin in OpenFGA is a design decision.

## A3-2 (#53) status

| Requirement | Status |
| --- | --- |
| Pre-registered run manifest | **Not done.** The node and toolchain are recorded above, after the fact; a manifest must be committed *before* the scaling run. |
| Many-core single-node sweep of the in-process engine | **Not done.** All timings here are single-core. |
| Separate single-node service sweep | **Not done.** |
| OPA/Cedar/Casbin on the same node, requests and commit | **Done** in this run. |
| Raw results + analysis script; `docs/BENCHMARKS.md` updated | **Partly.** Raw results are here; no analysis script; docs not updated. |

This run must not be reported as completing A3-2.
