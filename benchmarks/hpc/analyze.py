#!/usr/bin/env python3
"""Analysis for the A3-2 scale study (issue #53).  Reads only raw JSONL and the manifest.

* Verifies completeness first: every registered config must have exactly one PASS row
  (earlier FAIL rows from a fixed-and-resumed sweep are reported, not used).  Missing or
  failed configs make the script print FAIL and exit 1 -- nothing is summarised around a gap.
* Statistic (as registered): median over repetitions, 95% percentile-bootstrap interval of the
  median (seed 53, 10,000 resamples), min and max.  Speedup and efficiency against 1 thread.
* Deterministic: re-running on the same raw files reproduces summary.json/summary.md byte for byte.

Usage (repo root):
    python benchmarks/hpc/analyze.py --results benchmarks/results/hpc-scale-2026-12-14
    python benchmarks/hpc/analyze.py --results /tmp/smoke --smoke     # pipeline test only
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks" / "hpc" / "manifest.json"
RESAMPLES = 10_000


def bootstrap_median_ci(values: list[float], seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    n = len(values)
    meds = sorted(statistics.median(rng.choices(values, k=n)) for _ in range(RESAMPLES))
    return meds[int(0.025 * RESAMPLES)], meds[int(0.975 * RESAMPLES) - 1]


def summarise(values: list[float], seed: int) -> dict:
    lo, hi = bootstrap_median_ci(values, seed)
    return {"median": statistics.median(values), "ci95": [lo, hi], "min": min(values), "max": max(values), "n": len(values)}


def load(path: Path, keyfn) -> tuple[dict, list]:
    """PASS rows by key (exactly one each) and the list of FAIL rows."""
    passed, failed = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["status"] == "PASS":
            if keyfn(row) in passed:
                raise SystemExit(f"FAIL: duplicate PASS row for {keyfn(row)} in {path}")
            passed[keyfn(row)] = row
        else:
            failed.append(row)
    return passed, failed


def fmt(x: float, digits: int = 0) -> str:
    return f"{x:,.{digits}f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--smoke", action="store_true", help="analyse *-smoke.jsonl without completeness checks")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    seed = manifest["design"]["seed"]
    suffix = "-smoke" if args.smoke else ""
    raw = args.results / "raw"
    problems = []

    # ------------------------------------------------------------------ in-process
    ip_key = lambda r: (r["size"], r["threads"], r["rep"])
    ip_pass, ip_fail = load(raw / f"inprocess{suffix}.jsonl", ip_key)
    if not args.smoke:
        registered = {(c["size"], c["threads"], c["rep"]) for c in manifest["inprocess_configs"]}
        missing = sorted(registered - set(ip_pass))
        extra = sorted(set(ip_pass) - registered)
        if missing:
            problems.append(f"in-process: {len(missing)} registered configs without a PASS row, e.g. {missing[:3]}")
        if extra:
            problems.append(f"in-process: {len(extra)} unregistered configs, e.g. {extra[:3]}")
        heads = {r["git_head"] for r in ip_pass.values()}
        if len(heads) != 1:
            problems.append(f"in-process: rows come from {len(heads)} different commits: {sorted(heads)}")

    inproc = {}
    for size in manifest["design"]["inprocess"]["policy_sizes"]:
        for threads in manifest["design"]["inprocess"]["thread_counts"]:
            rows = [r["result"] for k, r in sorted(ip_pass.items()) if k[0] == size and k[1] == threads]
            if not rows:
                continue
            inproc.setdefault(size, {})[threads] = {
                "ops_per_s": summarise([r["ops_per_s"] for r in rows], seed),
                "p50_ns": statistics.median(r["latency_ns"]["p50"] for r in rows),
                "p99_ns": statistics.median(r["latency_ns"]["p99"] for r in rows),
                "p999_ns": statistics.median(r["latency_ns"]["p999"] for r in rows),
                "peak_rss_kb": max(r["peak_rss_kb"] for r in rows),
                "mismatches": sum(r["mismatches"] for r in rows),
                "errors": sum(r["errors"] for r in rows),
                "decisions": sum(r["ops"] for r in rows),
            }
        base = inproc.get(size, {}).get(1)
        for threads, cell in inproc.get(size, {}).items():
            if base:
                speedup = cell["ops_per_s"]["median"] / base["ops_per_s"]["median"]
                cell["speedup"] = speedup
                cell["efficiency"] = speedup / threads

    # ------------------------------------------------------------------ service
    sv_key = lambda r: (r["mode"], r["rep"], r["concurrency"])
    sv_pass, sv_fail = load(raw / f"service{suffix}.jsonl", sv_key)
    if not args.smoke:
        registered = {(r["mode"], r["rep"], c) for r in manifest["service_configs"] for c in r["concurrency_order"]}
        missing = sorted(registered - set(sv_pass))
        if missing:
            problems.append(f"service: {len(missing)} registered runs without a PASS row, e.g. {missing[:3]}")
    service = {}
    for mode in [m["name"] for m in manifest["design"]["service"]["modes"]]:
        for conc in manifest["design"]["service"]["concurrency"]:
            rows = [r for k, r in sorted(sv_pass.items()) if k[0] == mode and k[2] == conc]
            if not rows:
                continue
            service.setdefault(mode, {})[conc] = {
                "ops_per_s": summarise([r["result"]["ops_per_s"] for r in rows], seed),
                "p50_us": statistics.median(r["result"]["latency_ns"]["p50"] for r in rows) / 1e3,
                "p99_us": statistics.median(r["result"]["latency_ns"]["p99"] for r in rows) / 1e3,
                "server_rss_kb_max": max(r["server_rss_kb_after"] for r in rows),
                "mismatches": sum(r["result"]["mismatches"] for r in rows),
                "errors": sum(r["result"]["errors"] for r in rows),
                "decisions": sum(r["result"]["ops"] for r in rows),
            }

    if problems:
        for p in problems:
            print("FAIL:", p)
        return 1

    env = manifest["environment"]
    summary = {
        "manifest_git_head": env["git_head"], "measured_git_head": sorted({r["git_head"] for r in ip_pass.values()}),
        "node": {k: env[k] for k in ("cpu_model", "logical_cpus", "memory_total", "kernel", "cpufreq_governor")},
        "inprocess": {s: {str(t): c for t, c in cells.items()} for s, cells in inproc.items()},
        "service": {m: {str(c): v for c, v in cells.items()} for m, cells in service.items()},
        "failed_rows_not_used": {"inprocess": len(ip_fail), "service": len(sv_fail)},
        "totals": {
            "inprocess_decisions_checked": sum(c["decisions"] for cells in inproc.values() for c in cells.values()),
            "service_decisions_checked": sum(c["decisions"] for cells in service.values() for c in cells.values()),
            "mismatches": sum(c["mismatches"] for cells in inproc.values() for c in cells.values())
                          + sum(c["mismatches"] for cells in service.values() for c in cells.values()),
            "errors": sum(c["errors"] for cells in inproc.values() for c in cells.values())
                      + sum(c["errors"] for cells in service.values() for c in cells.values()),
        },
    }
    (args.results / f"summary{suffix}.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    md = [f"# A3-2 single-node scale study — summary{' (SMOKE, not a result)' if args.smoke else ''}", "",
          f"Node: {env['cpu_model']}, {env['logical_cpus']} logical CPUs, {env['memory_total'].split(':')[1].strip()}, "
          f"kernel {env['kernel']}, governor {env['cpufreq_governor']}. Measured commit(s): "
          + ", ".join(f"`{h[:12]}`" for h in summary["measured_git_head"]) + ".",
          "Median of repetitions with 95% bootstrap interval of the median. This node, corpus and commit only.", ""]
    md += ["## In-process (warm; one compiled policy shared by N pinned threads)", ""]
    for size, cells in inproc.items():
        md += [f"### Policy size: {size}", "",
               "| Threads | Decisions/s (median) | 95% CI | Speedup | Efficiency | p50 ns | p99 ns | p99.9 ns | Peak RSS MiB |",
               "| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for t, c in cells.items():
            o = c["ops_per_s"]
            md.append(f"| {t} | {fmt(o['median'])} | {fmt(o['ci95'][0])} – {fmt(o['ci95'][1])} | "
                      f"{c.get('speedup', 0):.2f} | {c.get('efficiency', 0):.2f} | {fmt(c['p50_ns'])} | "
                      f"{fmt(c['p99_ns'])} | {fmt(c['p999_ns'])} | {c['peak_rss_kb'] / 1024:.1f} |")
        md.append("")
    md += ["Marked boundaries: 20 threads = socket 0 full; 40 = all physical cores; 80 = all SMT threads.", "",
           "## Service (sidecar over loopback HTTP keep-alive; one server process)", "",
           "| Mode | Concurrency | Requests/s (median) | 95% CI | p50 µs | p99 µs | Server RSS MiB |",
           "| --- | ---: | ---: | --- | ---: | ---: | ---: |"]
    for mode, cells in service.items():
        for conc, c in cells.items():
            o = c["ops_per_s"]
            md.append(f"| {mode} | {conc} | {fmt(o['median'])} | {fmt(o['ci95'][0])} – {fmt(o['ci95'][1])} | "
                      f"{fmt(c['p50_us'], 1)} | {fmt(c['p99_us'], 1)} | {c['server_rss_kb_max'] / 1024:.1f} |")
    t = summary["totals"]
    md += ["", f"Decisions checked against expected: {fmt(t['inprocess_decisions_checked'])} in process, "
               f"{fmt(t['service_decisions_checked'])} through the service; mismatches {t['mismatches']}, errors {t['errors']}.",
           f"FAIL rows from resumed runs (not used): {summary['failed_rows_not_used']}."]
    (args.results / f"summary{suffix}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"OK: wrote {args.results / f'summary{suffix}.md'}; decisions checked "
          f"{fmt(t['inprocess_decisions_checked'] + t['service_decisions_checked'])}, "
          f"mismatches {t['mismatches']}, errors {t['errors']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
