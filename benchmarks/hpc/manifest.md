# A3-2 scale study — pre-registered manifest

Written before any measurement; the sweep drivers execute exactly the config lists in
`manifest.json`. See `docs/BENCHMARKS.md` for results.

## Node

- CPU: Intel(R) Xeon(R) Gold 6248 CPU @ 2.50GHz, 80 logical CPUs
- Memory: MemTotal:       131489644 kB
- Kernel / OS: 6.8.0-138-generic / Ubuntu 22.04.5 LTS
- cpufreq governor: powersave
- Placement order: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79]
- Toolchain: clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6); go version go1.27.5 linux/amd64; Python 3.11.18
- Release flags: {'CMAKE_BUILD_TYPE': 'Release', 'CMAKE_C_COMPILER': '/home/user3/miniconda3/envs/yog/bin/clang', 'CMAKE_C_FLAGS': '', 'CMAKE_C_FLAGS_RELEASE': '-O3 -DNDEBUG', 'project_warnings': '-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror (yog/CMakeLists.txt)'}
- Code at registration: `431e04f594f5900aa5053003ac8adc38522bde08` (a3-2/hpc-results-sema-leak-fix)

## Design

```json
{
  "question": "How do YOG decision throughput and latency scale with threads and policy size on one many-core node, in process and behind the single-process sidecar service?",
  "seed": 53,
  "inprocess": {
    "harness": "yog/build-release/bench_scale (Release build of yog/tests/bench/bench_scale.c)",
    "boundary": "warm, in-process: one compiled Yog shared by N pinned threads calling yog_check()",
    "policy_sizes": [
      "small",
      "medium",
      "large"
    ],
    "thread_counts": [
      1,
      2,
      4,
      8,
      16,
      20,
      32,
      40,
      60,
      80
    ],
    "placement": "socket-0 physical cores, then socket-1 physical cores, then SMT siblings in the same order",
    "warmup_s": 2.0,
    "duration_s": 10.0,
    "sample_every": 16,
    "repetitions": 5,
    "order": "all (size, threads, rep) configs shuffled with the seed"
  },
  "service": {
    "server": "python -m yog_platform serve (ThreadingHTTPServer, single process), signed bundle",
    "boundary": "service over loopback HTTP/1.1 keep-alive; not a network service",
    "policy_size": "medium",
    "modes": [
      {
        "name": "library-nocache",
        "engine": "library",
        "cache_ttl": 0,
        "tcp_nodelay": true,
        "note": "primary: in-process ctypes engine, no decision cache"
      },
      {
        "name": "yogc-nocache",
        "engine": "yogc",
        "cache_ttl": 0,
        "tcp_nodelay": true,
        "note": "yogc batch-json subprocess engine, no decision cache"
      },
      {
        "name": "library-cache",
        "engine": "library",
        "cache_ttl": 30,
        "tcp_nodelay": true,
        "note": "decision cache on: measures the cache, not the engine"
      },
      {
        "name": "library-nocache-nagle",
        "engine": "library",
        "cache_ttl": 0,
        "tcp_nodelay": false,
        "note": "pre-fix behaviour (TCP_NODELAY off, reproduced by the launcher) to quantify the Nagle/delayed-ACK fix found while preparing this study"
      }
    ],
    "client_keepalive": true,
    "concurrency": [
      1,
      2,
      4,
      8,
      16,
      32,
      64
    ],
    "client": "benchmarks/hpc/loadgen (Go, closed loop, one keep-alive connection per worker)",
    "server_cpus": "socket 0 (physical + siblings)",
    "client_cpus": "socket 1 (physical + siblings)",
    "warmup_s": 3.0,
    "duration_s": 20.0,
    "repetitions": 5,
    "order": "modes in the listed order (one server start per mode and repetition); concurrency shuffled with the seed"
  },
  "correctness": "every decision is compared with the expected one; any error or mismatch fails the run",
  "analysis": {
    "script": "benchmarks/hpc/analyze.py (reads only raw JSONL and this manifest)",
    "statistic": "median over repetitions with a 95% percentile-bootstrap interval (seed 53, 10,000 resamples); min and max also reported",
    "derived": "speedup = median ops/s at N threads / median ops/s at 1 thread; efficiency = speedup / N",
    "marked_boundaries": "20 threads (socket 0 full), 40 (all physical cores), 80 (all SMT threads)"
  },
  "claims": {
    "will": "throughput, latency percentiles, scaling and RSS on this node, for this corpus and commit",
    "will_not": [
      "generalise to other CPUs, nodes, clusters or corpora",
      "treat the loopback service sweep as a network-service result",
      "compare engines at many cores (only YOG is swept; the cross-engine run is single-core)"
    ]
  }
}
```

In-process configs: 150; service (mode, rep) runs: 20 × 7 concurrency levels.

## Corpus SHA-256

- `common-small.yog`: `663299a3cec2cd3b23e09164f0cb0ea5eee0555102960d18b12fd71e6f903c41`
- `workload-common-small.json`: `f50df6ce73d869d254d9aa7315c6e441929d301612554ae52d5ba5fe28956908`
- `common-medium.yog`: `6de059ecb35828eb4de9f860edb7673184435c6444e1c4109d7235e6383d15d7`
- `workload-common-medium.json`: `b972eb059f43b8cb334855b158db0ba456a863766aa8a86a69c3f3c1304793ae`
- `common-large.yog`: `be7c5439e84e6b53e7481822b2e00bfc0c1704705576d636f273067580f8383c`
- `workload-common-large.json`: `21a0371e049adfb087b57836eab403d342283f01324a4c1a7e85e4e27496ed84`
