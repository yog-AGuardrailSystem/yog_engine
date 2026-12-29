# Fair cross-engine comparison

Generated: 2026-12-11T07:15:38.297283+00:00
Commit: `c68b262f29d5fd8e162dee1be51959a244df224a`

Each boundary compares engines that run in the **same language runtime**,
in process. Cells are p50 microseconds with a 95% percentile bootstrap
interval over independent run medians. Every engine returned the expected
decision for every request; a mismatch would have aborted the run.

Corpus profile: `common`. Config: 10 runs x 500 calls after 50 warm-up calls per request.
CPU: pinned to CPU 0.

## Boundary: `python-in-process`

YOG-Python (ctypes) and Casbin both run in CPython. Native runtime: same.

### small

| request | yog-python | casbin |
| --- | ---: | ---: |
| admin allow | 5.3 [5.3, 5.3] | 55.1 [54.7, 61.6] |
| team join allow | 5.5 [5.5, 5.5] | 66.9 [66.0, 67.2] |
| guest default deny | 5.3 [5.3, 5.3] | 89.7 [88.8, 96.7] |
| unmapped deny | 5.3 [5.3, 5.4] | 89.7 [89.2, 90.1] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-python | 57.6 [57.5, 59.8] |
| casbin | 641.4 [633.1, 674.1] |

### medium

| request | yog-python | casbin |
| --- | ---: | ---: |
| admin allow | 5.3 [5.3, 5.4] | 55.5 [55.4, 55.9] |
| team join allow | 5.6 [5.6, 5.6] | 67.2 [66.9, 73.7] |
| guest default deny | 5.3 [5.3, 5.3] | 177.1 [177.0, 177.3] |
| unmapped deny | 5.3 [5.3, 5.3] | 177.3 [177.0, 181.1] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-python | 829.8 [825.0, 834.9] |
| casbin | 3,126.4 [3,043.6, 3,318.9] |

### large

| request | yog-python | casbin |
| --- | ---: | ---: |
| admin allow | 5.4 [5.4, 5.4] | 56.1 [55.6, 56.3] |
| team join allow | 5.7 [5.7, 5.7] | 68.8 [68.2, 75.7] |
| guest default deny | 5.5 [5.4, 5.5] | 629.4 [625.9, 632.4] |
| unmapped deny | 5.5 [5.4, 5.5] | 629.8 [629.0, 631.2] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-python | 29,341.8 [29,156.6, 29,523.2] |
| casbin | 25,614.4 [25,129.1, 27,508.0] |

## Boundary: `rust-in-process`

YOG-Rust (safe wrapper) and the Cedar Rust SDK both run in a Rust process. Native runtime: same.

### small

| request | yog-rust | cedar-rust |
| --- | ---: | ---: |
| admin allow | 0.6 [0.6, 0.6] | 4.6 [4.6, 4.7] |
| team join allow | 0.8 [0.8, 0.8] | 4.4 [4.3, 4.4] |
| guest default deny | 0.7 [0.7, 0.7] | 3.9 [3.9, 4.0] |
| unmapped deny | 0.7 [0.7, 0.7] | 3.9 [3.9, 4.0] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-rust | 79.6 [78.9, 80.3] |
| cedar-rust | 1,966.8 [1,911.4, 2,101.6] |

### medium

| request | yog-rust | cedar-rust |
| --- | ---: | ---: |
| admin allow | 0.7 [0.7, 0.7] | 4.7 [4.7, 5.3] |
| team join allow | 0.8 [0.8, 0.8] | 4.4 [4.4, 4.9] |
| guest default deny | 0.7 [0.7, 0.7] | 4.0 [3.9, 4.4] |
| unmapped deny | 0.7 [0.7, 0.7] | 4.1 [4.0, 4.4] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-rust | 871.1 [868.5, 898.3] |
| cedar-rust | 5,637.4 [5,617.7, 5,790.1] |

### large

| request | yog-rust | cedar-rust |
| --- | ---: | ---: |
| admin allow | 0.6 [0.6, 0.7] | 4.7 [4.6, 5.2] |
| team join allow | 0.9 [0.9, 0.9] | 4.4 [4.4, 4.7] |
| guest default deny | 0.8 [0.8, 0.8] | 4.0 [3.9, 4.1] |
| unmapped deny | 0.8 [0.8, 0.8] | 4.0 [3.9, 4.1] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-rust | 29,053.4 [28,963.0, 29,234.1] |
| cedar-rust | 35,537.3 [35,279.9, 36,049.9] |

## Boundary: `go-in-process`

YOG-Go calls the C ABI via syscall/cgo; OPA is the Go SDK. Both run in a Go process, but only the YOG side pays an FFI boundary. Read the two as bounds, not as a pure engine comparison.

### small

| request | yog-go | opa-go |
| --- | ---: | ---: |
| admin allow | 1.2 [1.1, 1.2] | 34.1 [32.9, 35.8] |
| team join allow | 1.4 [1.3, 1.4] | 28.7 [28.4, 29.9] |
| guest default deny | 1.2 [1.1, 1.3] | 24.4 [24.0, 25.1] |
| unmapped deny | 1.2 [1.1, 1.3] | 23.9 [23.6, 24.2] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-go | 94.8 [93.1, 98.7] |
| opa-go | 842.6 [795.4, 964.6] |

### medium

| request | yog-go | opa-go |
| --- | ---: | ---: |
| admin allow | 1.1 [1.1, 1.1] | 96.1 [95.8, 98.1] |
| team join allow | 1.3 [1.3, 1.3] | 93.9 [92.4, 96.7] |
| guest default deny | 1.1 [1.1, 1.2] | 87.4 [86.7, 99.7] |
| unmapped deny | 1.1 [1.1, 1.2] | 88.2 [86.9, 89.5] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-go | 944.0 [921.8, 1,028.2] |
| opa-go | 813.0 [783.5, 1,000.8] |

### large

| request | yog-go | opa-go |
| --- | ---: | ---: |
| admin allow | 1.1 [1.1, 1.2] | 1,008.9 [964.6, 1,029.9] |
| team join allow | 1.3 [1.3, 1.5] | 1,003.2 [977.7, 1,025.0] |
| guest default deny | 1.2 [1.2, 1.4] | 1,000.6 [981.1, 1,030.0] |
| unmapped deny | 1.2 [1.2, 1.4] | 1,004.2 [967.9, 1,030.5] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-go | 29,445.0 [29,364.1, 29,605.2] |
| opa-go | 889.7 [872.8, 935.9] |

## Boundary: `c-reference`

YOG's native C harness. This is the engine's best case and is cross-language against every other row; it is context, not fairness evidence.

### small

| request | yog-c |
| --- | ---: |
| admin allow | 0.4 [0.4, 0.4] |
| team join allow | 0.6 [0.6, 0.6] |
| guest default deny | 0.4 [0.4, 0.4] |
| unmapped deny | 0.4 [0.4, 0.4] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-c | 54.8 [54.7, 55.2] |

### medium

| request | yog-c |
| --- | ---: |
| admin allow | 0.4 [0.4, 0.4] |
| team join allow | 0.6 [0.6, 0.6] |
| guest default deny | 0.5 [0.5, 0.5] |
| unmapped deny | 0.5 [0.5, 0.5] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-c | 692.3 [690.8, 694.3] |

### large

| request | yog-c |
| --- | ---: |
| admin allow | 0.4 [0.4, 0.4] |
| team join allow | 0.7 [0.7, 0.7] |
| guest default deny | 0.5 [0.5, 0.5] |
| unmapped deny | 0.5 [0.5, 0.6] |

Load time (compile / parse / prepare), p50 µs [95% CI]:

| engine | load |
| --- | ---: |
| yog-c | 22,876.7 [22,830.0, 22,902.1] |

## How to read this

- Same-runtime pairs are the evidence. The `c-reference` boundary is the
  C engine's best case and is not a fairness claim.
- The `go-in-process` pair is asymmetric: YOG crosses an FFI boundary and
  OPA does not. Treat the two numbers as bounds on the engine difference.
- The corpus is the feature-matched `common` profile. Casbin cannot express
  the numeric clearance clause; `equivalence.md` records the measured cost
  of that gap on the `full` profile.
- Agreeing on this corpus is evidence, not proof of language equivalence.

## Versions and environment

| item | value |
| --- | --- |
| Python | 3.11.18 |
| Platform | Linux-6.8.0-138-generic-x86_64-with-glibc2.35 |
| Machine | x86_64 |
| yog | source c68b262 (shared library + bindings) |
| casbin | Traceback (most recent call last): |
| opa | v1.22.4 (Go SDK) |
| cedar | cedar-policy 4.14.1 (Rust SDK) |
