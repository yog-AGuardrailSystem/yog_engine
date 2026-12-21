# A3-2 single-node scale study — results (2026-12-14)

Issue #53. Write-up: [`docs/BENCHMARKS.md`](../../../docs/BENCHMARKS.md) section 8.2.
Design and environment, fixed before measurement: [`benchmarks/hpc/manifest.json`](../../hpc/manifest.json)
(committed in `9f96130`; every row here was measured at that commit).

| File | Contents |
| --- | --- |
| `raw/inprocess.jsonl` | one line per in-process run (150): config, load average, exit code, full `bench_scale` output |
| `raw/service.jsonl` | one line per service run (140): mode, concurrency, server RSS, full `loadgen` output |
| `inputs/*.tsv` | the request workloads exactly as fed to the harnesses (label, actor, action, resource, expected) |
| `logs/run.log` | console output of the whole run (one PASS/FAIL line per run) |
| `logs/sidecar.log` | sidecar start-up lines for each service run |
| `summary.md` / `summary.json` | produced by `benchmarks/hpc/analyze.py` from `raw/` and the manifest |

All 150 + 140 registered runs passed; 31,356,152,384 in-process and 3,379,837 service decisions were
checked against the expected decision with 0 mismatches and 0 errors.

## Reproduce

```bash
python benchmarks/gen_corpus.py && python benchmarks/gen_requests.py     # corpus; compare SHA-256 with the manifest
cmake -S yog -B yog/build-release -DCMAKE_BUILD_TYPE=Release && cmake --build yog/build-release
python benchmarks/hpc/scale_sweep.py   --out <dir>     # in-process, ~31 min on this node
python benchmarks/hpc/service_sweep.py --out <dir>     # service, ~53 min
python benchmarks/hpc/analyze.py       --results <dir>
```

Re-running only `analyze.py` on this folder reproduces `summary.md` and `summary.json` byte for byte.
