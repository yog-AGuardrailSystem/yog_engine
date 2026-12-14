#!/usr/bin/env python3
"""Write the pre-registered run manifest for the A3-2 single-node scale study (issue #53).

The manifest fixes the experiment design *before* any measurement and records the
node and toolchain as measured.  The sweep drivers (``scale_sweep.py`` and
``service_sweep.py``) read their configuration lists from this file, so what runs
is exactly what was registered.  Commit the manifest before running the sweeps.

Usage (from the repo root, inside the toolchain environment):
    python benchmarks/hpc/make_manifest.py
Writes benchmarks/hpc/manifest.json and benchmarks/hpc/manifest.md.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import platform
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HPC = ROOT / "benchmarks" / "hpc"
GENERATED = ROOT / "benchmarks" / "generated"
SIZES = ("small", "medium", "large")

# ---------------------------------------------------------------------------------------------
# Design, fixed in advance.  Changing anything here after the manifest commit invalidates the run.
# ---------------------------------------------------------------------------------------------
DESIGN = {
    "question": (
        "How do YOG decision throughput and latency scale with threads and policy size on one "
        "many-core node, in process and behind the single-process sidecar service?"
    ),
    "seed": 53,
    "inprocess": {
        "harness": "yog/build-release/bench_scale (Release build of yog/tests/bench/bench_scale.c)",
        "boundary": "warm, in-process: one compiled Yog shared by N pinned threads calling yog_check()",
        "policy_sizes": list(SIZES),
        "thread_counts": [1, 2, 4, 8, 16, 20, 32, 40, 60, 80],
        "placement": "socket-0 physical cores, then socket-1 physical cores, then SMT siblings in the same order",
        "warmup_s": 2.0,
        "duration_s": 10.0,
        "sample_every": 16,
        "repetitions": 5,
        "order": "all (size, threads, rep) configs shuffled with the seed",
    },
    "service": {
        "server": "python -m yog_platform serve (ThreadingHTTPServer, single process), signed bundle",
        "boundary": "service over loopback HTTP/1.1 keep-alive; not a network service",
        "policy_size": "medium",
        "modes": [
            {"name": "library-nocache", "engine": "library", "cache_ttl": 0, "tcp_nodelay": True,
             "note": "primary: in-process ctypes engine, no decision cache"},
            {"name": "yogc-nocache", "engine": "yogc", "cache_ttl": 0, "tcp_nodelay": True,
             "note": "yogc batch-json subprocess engine, no decision cache"},
            {"name": "library-cache", "engine": "library", "cache_ttl": 30, "tcp_nodelay": True,
             "note": "decision cache on: measures the cache, not the engine"},
            {"name": "library-nocache-nagle", "engine": "library", "cache_ttl": 0, "tcp_nodelay": False,
             "note": "pre-fix behaviour (TCP_NODELAY off, reproduced by the launcher) to quantify the "
                     "Nagle/delayed-ACK fix found while preparing this study"},
        ],
        "client_keepalive": True,
        "concurrency": [1, 2, 4, 8, 16, 32, 64],
        "client": "benchmarks/hpc/loadgen (Go, closed loop, one keep-alive connection per worker)",
        "server_cpus": "socket 0 (physical + siblings)",
        "client_cpus": "socket 1 (physical + siblings)",
        "warmup_s": 3.0,
        "duration_s": 20.0,
        "repetitions": 5,
        "order": "modes in the listed order (one server start per mode and repetition); concurrency shuffled with the seed",
    },
    "correctness": "every decision is compared with the expected one; any error or mismatch fails the run",
    "analysis": {
        "script": "benchmarks/hpc/analyze.py (reads only raw JSONL and this manifest)",
        "statistic": "median over repetitions with a 95% percentile-bootstrap interval (seed 53, 10,000 resamples); min and max also reported",
        "derived": "speedup = median ops/s at N threads / median ops/s at 1 thread; efficiency = speedup / N",
        "marked_boundaries": "20 threads (socket 0 full), 40 (all physical cores), 80 (all SMT threads)",
    },
    "claims": {
        "will": "throughput, latency percentiles, scaling and RSS on this node, for this corpus and commit",
        "will_not": [
            "generalise to other CPUs, nodes, clusters or corpora",
            "treat the loopback service sweep as a network-service result",
            "compare engines at many cores (only YOG is swept; the cross-engine run is single-core)",
        ],
    },
}


def sh(cmd: list[str]) -> str:
    """Run a command and return stdout; record the failure text instead of hiding it."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        return f"UNAVAILABLE: {exc}"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cpu_placement() -> list[int]:
    """Physical cores of each socket in order, then their SMT siblings, from sysfs."""
    base = Path("/sys/devices/system/cpu")
    cpus = sorted(int(p.name[3:]) for p in base.glob("cpu[0-9]*"))
    first, second = [], []
    seen = set()
    for cpu in sorted(cpus, key=lambda c: (int((base / f"cpu{c}/topology/physical_package_id").read_text()), c)):
        siblings = [int(x) for x in re.split(r"[,-]", (base / f"cpu{cpu}/topology/thread_siblings_list").read_text().strip())]
        if cpu in seen:
            continue
        first.append(cpu)
        seen.update(siblings)
        second.extend(s for s in siblings if s != cpu)
    return first + second


def socket_cpus(socket: int) -> list[int]:
    base = Path("/sys/devices/system/cpu")
    return sorted(int(p.name[3:]) for p in base.glob("cpu[0-9]*")
                  if int((p / "topology/physical_package_id").read_text()) == socket)


def cmake_flags() -> dict:
    cache = ROOT / "yog" / "build-release" / "CMakeCache.txt"
    wanted = ("CMAKE_C_COMPILER:", "CMAKE_BUILD_TYPE:", "CMAKE_C_FLAGS:", "CMAKE_C_FLAGS_RELEASE:")
    out = {}
    for line in cache.read_text().splitlines():
        for key in wanted:
            if line.startswith(key):
                out[key.rstrip(":")] = line.split("=", 1)[1]
    out["project_warnings"] = "-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror (yog/CMakeLists.txt)"
    return out


def main() -> int:
    missing = [s for s in SIZES if not (GENERATED / f"common-{s}.yog").exists()]
    if missing:
        print(f"FAIL: corpus missing for {missing}; run benchmarks/gen_corpus.py and gen_requests.py first")
        return 1

    placement = cpu_placement()
    inproc = DESIGN["inprocess"]
    if max(inproc["thread_counts"]) > len(placement):
        print(f"FAIL: design needs {max(inproc['thread_counts'])} CPUs, node has {len(placement)}")
        return 1

    # Explicit, shuffled config lists: the drivers execute exactly these.
    rng = random.Random(DESIGN["seed"])
    inproc_configs = [{"size": s, "threads": t, "rep": r, "cpus": placement[:t]}
                      for s in SIZES for t in inproc["thread_counts"] for r in range(1, inproc["repetitions"] + 1)]
    rng.shuffle(inproc_configs)
    service_configs = []
    svc = DESIGN["service"]
    for rep in range(1, svc["repetitions"] + 1):
        for mode in svc["modes"]:
            conc = list(svc["concurrency"])
            rng.shuffle(conc)
            service_configs.append({"mode": mode["name"], "rep": rep, "concurrency_order": conc})

    lscpu = sh(["lscpu"])
    environment = {
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "git_head": sh(["git", "-C", str(ROOT), "rev-parse", "HEAD"]),
        "git_branch": sh(["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"]),
        "hostname_hash": hashlib.sha256(platform.node().encode()).hexdigest()[:12],
        "cpu_model": next((l.split(":", 1)[1].strip() for l in lscpu.splitlines() if l.startswith("Model name")), "unknown"),
        "lscpu": lscpu,
        "logical_cpus": os.cpu_count(),
        "placement_order": placement,
        "socket0_cpus": socket_cpus(0),
        "socket1_cpus": socket_cpus(1),
        "memory_total": next((l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemTotal")), ""),
        "kernel": platform.release(),
        "os": sh(["sh", "-c", ". /etc/os-release && echo $PRETTY_NAME"]),
        "cpufreq_governor": sh(["cat", "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"]),
        "load_average_at_manifest": Path("/proc/loadavg").read_text().strip(),
        "toolchain": {
            "cc": sh([os.environ.get("CC", "clang"), "--version"]).splitlines()[0],
            "go": sh(["go", "version"]),
            "python": sys.version.split()[0],
            "cmake": sh(["cmake", "--version"]).splitlines()[0],
        },
        "build_flags": cmake_flags(),
        "corpus": {
            "generator": "benchmarks/gen_corpus.py + benchmarks/gen_requests.py (deterministic)",
            "sha256": {p.name: sha256(p) for s in SIZES
                       for p in (GENERATED / f"common-{s}.yog", GENERATED / f"workload-common-{s}.json")},
        },
        "notes": [
            "shared lab workstation, not an exclusive cluster node; load average is logged per run",
            "cpufreq governor is not under our control (no root)",
        ],
    }
    manifest = {"schema": "yog-a3-2-manifest/1", "issue": 53, "design": DESIGN, "environment": environment,
                "inprocess_configs": inproc_configs, "service_configs": service_configs}

    HPC.mkdir(parents=True, exist_ok=True)
    (HPC / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    e = environment
    md = [
        "# A3-2 scale study — pre-registered manifest", "",
        "Written before any measurement; the sweep drivers execute exactly the config lists in",
        "`manifest.json`. See `docs/BENCHMARKS.md` for results.", "",
        "## Node", "",
        f"- CPU: {e['cpu_model']}, {e['logical_cpus']} logical CPUs",
        f"- Memory: {e['memory_total']}",
        f"- Kernel / OS: {e['kernel']} / {e['os']}",
        f"- cpufreq governor: {e['cpufreq_governor']}",
        f"- Placement order: {e['placement_order']}",
        f"- Toolchain: {e['toolchain']['cc']}; {e['toolchain']['go']}; Python {e['toolchain']['python']}",
        f"- Release flags: {e['build_flags']}",
        f"- Code at registration: `{e['git_head']}` ({e['git_branch']})", "",
        "## Design", "", "```json", json.dumps(DESIGN, indent=2), "```", "",
        f"In-process configs: {len(inproc_configs)}; service (mode, rep) runs: {len(service_configs)} "
        f"× {len(svc['concurrency'])} concurrency levels.", "",
        "## Corpus SHA-256", "",
    ] + [f"- `{k}`: `{v}`" for k, v in e["corpus"]["sha256"].items()]
    (HPC / "manifest.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"wrote {HPC / 'manifest.json'} ({len(inproc_configs)} in-process configs, "
          f"{len(service_configs)} service runs x {len(svc['concurrency'])} concurrency levels)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
