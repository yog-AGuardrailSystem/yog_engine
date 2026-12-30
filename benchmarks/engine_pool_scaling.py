#!/usr/bin/env python3
"""Measure PooledEngine throughput across worker counts and check determinism.

Standalone evidence script for RFC-U5 criterion 1 (standard library plus this repository).
It uses a CPU-bound policy (a three-way join over 30 facts) so C evaluation work dominates
Python subprocess/JSON wrapper overhead; a tiny policy is wrapper-bound and does not show the
engine pool's multi-core scaling.  For each requested worker count it builds a pool via
``yog_platform.engine.make_engine``, runs the configured number of concurrent client threads,
checks every result against the 1-worker baseline, and writes
``benchmarks/results/engine_pool_scaling-YYYYMMDD.json``.

Usage:
    python benchmarks/engine_pool_scaling.py [--yogc PATH] [--requests N] [--concurrency T]
                                              [--workers W1,W2,...]
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from yog_platform.engine import make_engine

DEFAULT_OUT = HERE / "results"
FANOUT_FACTS = 30


def build_policy() -> str:
    facts = "\n".join(f"fact item(i{i})" for i in range(FANOUT_FACTS))
    return (
        "version 2\n"
        "input arg(text, any)\n"
        f"{facts}\n"
        "rule scan(A, B, C):\n"
        "    item(A)\n"
        "    item(B)\n"
        "    item(C)\n"
        "deny run_tool(U, R):\n"
        "    scan(A, B, C)\n"
        '    A == "never"\n'
        "allow run_tool(U, R):\n"
        '    arg("input.path", P)\n'
        '    under(P, "/workspace")\n'
    )


# One ALLOW and one DENY request.  Both traverse the CPU-bound join rule first.
REQUESTS = [
    {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
     "args": {"input": {"path": "/workspace/notes.txt"}}},
    {"actor": "agent-1", "action": "run_tool", "resource": "read_file",
     "args": {"input": {"path": "/etc/passwd"}}},
]


def find_yogc(explicit: str | None = None) -> str | None:
    """Resolve a usable yogc the same way tests/integration/_support.py does."""
    name = "yogc.exe" if os.name == "nt" else "yogc"
    if explicit:
        candidates = [explicit]
    else:
        configured = os.environ.get("YOGC")
        if configured:
            candidates = [configured]
        else:
            candidates = sorted(glob.glob(str(ROOT / "yog" / "build*" / name)))
            candidates.extend(sorted(glob.glob(str(ROOT / "yog" / "build*" / "Debug" / name))))
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        try:
            probe = subprocess.run([candidate, "--version"], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0:
            return str(Path(candidate).resolve())
    return None


def _percentile_ms(ordered_ns: list[int], fraction: float) -> float:
    if not ordered_ns:
        return 0.0
    index = min(len(ordered_ns) - 1, max(0, int(fraction * len(ordered_ns))))
    return round(ordered_ns[index] / 1_000_000.0, 4)


def _run_load(engine, requests_per_thread: int, concurrency: int, baseline: list[dict]):
    results: list[list[dict]] = [[] for _ in range(concurrency)]
    latencies_ns: list[list[int]] = [[] for _ in range(concurrency)]
    errors: list[tuple[int, BaseException]] = []

    def worker(thread_index: int) -> None:
        out = []
        local_latencies = []
        try:
            base = thread_index * requests_per_thread
            for i in range(requests_per_thread):
                request = REQUESTS[(base + i) % len(REQUESTS)]
                started_ns = time.perf_counter_ns()
                result = engine.check(request)
                local_latencies.append(time.perf_counter_ns() - started_ns)
                out.append(result)
        except BaseException as exc:
            errors.append((thread_index, exc))
        results[thread_index] = out
        latencies_ns[thread_index] = local_latencies

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(concurrency)]
    started = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    seconds = time.perf_counter() - started
    if errors:
        raise RuntimeError(f"worker {errors[0][0]} failed: {type(errors[0][1]).__name__}: {errors[0][1]}")
    correct = True
    for thread_index, out in enumerate(results):
        base = thread_index * requests_per_thread
        for i, result in enumerate(out):
            if result != baseline[(base + i) % len(REQUESTS)]:
                correct = False
                break
        if not correct:
            break
    ordered = sorted(value for thread_latencies in latencies_ns for value in thread_latencies)
    total = requests_per_thread * concurrency
    return {
        "requests": total,
        "seconds": round(seconds, 4),
        "rps": round(total / seconds, 2) if seconds > 0 else 0.0,
        "p50_ms": _percentile_ms(ordered, 0.50),
        "p99_ms": _percentile_ms(ordered, 0.99),
        "p999_ms": _percentile_ms(ordered, 0.999),
        "correct": correct,
    }


def _default_workers(cores: int) -> list[int]:
    limit = max(1, min(int(cores), 16))
    counts = [1]
    candidate = 2
    while candidate <= limit:
        counts.append(candidate)
        candidate *= 2
    if counts[-1] != limit:
        counts.append(limit)
    return counts


def _git_commit() -> str | None:
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                                check=False, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    commit = result.stdout.strip()
    return commit or None


def main(argv=None) -> int:
    cores = os.cpu_count() or 1
    default_workers = _default_workers(cores)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--yogc", help="path to yogc (defaults to YOGC or yog/build*/yogc)")
    parser.add_argument("--requests", type=int, default=100, help="requests issued by each client thread")
    parser.add_argument("--concurrency", type=int, default=None,
                        help="number of client threads (defaults to the largest worker count)")
    parser.add_argument("--workers", default=None,
                        help="comma-separated pool worker counts (default: powers of two up to host cores)")
    args = parser.parse_args(argv)
    if args.requests < 1:
        parser.error("--requests must be >= 1")
    if args.workers is not None:
        try:
            worker_counts = [int(part) for part in args.workers.split(",") if part.strip()]
        except ValueError:
            parser.error("--workers must be a comma-separated list of positive integers")
        if not worker_counts or any(count < 1 for count in worker_counts):
            parser.error("--workers must be a comma-separated list of positive integers")
    else:
        worker_counts = default_workers
    concurrency = args.concurrency if args.concurrency is not None else max(worker_counts)
    if concurrency < 1:
        parser.error("--concurrency must be >= 1")
    yogc = find_yogc(args.yogc)
    if yogc is None:
        parser.error("no usable yogc executable found (build yog/ or set YOGC)")
    policy_text = build_policy()
    rows = []
    all_correct = True
    with tempfile.TemporaryDirectory(prefix="yog-pool-bench-") as tmp:
        work = Path(tmp)
        baseline_engine = make_engine(policy_text, str(work / "baseline"), yogc_path=yogc, workers=1)
        try:
            baseline = [baseline_engine.check(request) for request in REQUESTS]
        finally:
            baseline_engine.close()
        for workers in worker_counts:
            engine = make_engine(policy_text, str(work / f"workers-{workers}"), yogc_path=yogc,
                                 workers=workers, max_queue_depth=max(64, concurrency * 2))
            try:
                row = _run_load(engine, args.requests, concurrency, baseline)
            finally:
                engine.close()
            all_correct = all_correct and row.pop("correct")
            row = {"workers": workers, **row}
            rows.append(row)
    result = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "host_cores": cores,
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "policy": f"fanout-{FANOUT_FACTS}",
        "requests_per_thread": args.requests,
        "concurrency": concurrency,
        "workers": rows,
        "all_results_correct": all_correct,
    }
    DEFAULT_OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
    out_path = DEFAULT_OUT / f"engine_pool_scaling-{stamp}.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"yogc: {yogc}")
    print(f"policy: {result['policy']} | host_cores: {cores} | python: {result['python_version']}")
    print(f"concurrency: {concurrency} | requests_per_thread: {args.requests}")
    print(f"{'workers':>7} {'requests':>8} {'seconds':>9} {'rps':>10} {'p50_ms':>8} {'p99_ms':>8} {'p999_ms':>8}")
    for row in rows:
        print(f"{row['workers']:>7} {row['requests']:>8} {row['seconds']:>9.4f} {row['rps']:>10.2f} "
              f"{row['p50_ms']:>8.4f} {row['p99_ms']:>8.4f} {row['p999_ms']:>8.4f}")
    print(f"all_results_correct: {all_correct}")
    print(f"wrote {out_path}")
    return 0 if all_correct else 1


if __name__ == "__main__":
    sys.exit(main())
