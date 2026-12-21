# OpenFGA Equivalence & Stress Benchmarks

Generated 2026-12-11T08:22:40+00:00.
Platform: `Linux-6.8.0-138-generic-x86_64-with-glibc2.35`; Python `3.11.18`; commit `c68b262f29d5fd8e162dee1be51959a244df224a`.

## OpenFGA (`common` corpus, local tuple-graph evaluator)

Total checked: **900**, mismatches: **0**.

| Size | Checked | Mismatches |
| --- | ---: | ---: |
| small | 300 | 0 |
| medium | 300 | 0 |
| large | 300 | 0 |

## Concurrent Throughput (`ReferencePDP`)

| Threads | Calls | Throughput (ops/s) | p50 (µs) | p95 (µs) | p99 (µs) | Errors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 500 | 19291.5 | 42.9 | 75.86 | 206.5 | 0 |
| 2 | 1000 | 14861.0 | 67.89 | 79.38 | 444.39 | 0 |
| 4 | 2000 | 14253.9 | 67.94 | 81.02 | 392.06 | 0 |
| 8 | 4000 | 13997.7 | 68.48 | 81.57 | 2451.28 | 0 |

## Memory Ceiling (2,000 facts)

- Decision: `ALLOW`
- Peak traced Python heap: **2849.7 KiB**
- `yogc validate` passed: `True`
