#!/usr/bin/env python3
"""In-process many-core sweep for A3-2 (issue #53).

Runs every in-process config listed in benchmarks/hpc/manifest.json through
yog/build-release/bench_scale, in the manifest's (pre-registered, shuffled) order.

Behaviour, so nothing can be skipped silently:
* each finished run is appended to <out>/raw/inprocess.jsonl immediately (checkpoint);
* a rerun resumes: configs already in the file with status PASS are not repeated;
* one line per run is printed: RUN i/N, inputs, ops/s, p50/p99, mismatches, PASS/FAIL;
* any non-zero exit, error, decision mismatch or pin failure stops the sweep with FAIL
  and exit status 1 (fix the cause, then rerun to resume);
* at the end every registered config must be present exactly once with PASS, otherwise
  the script prints FAIL and exits 1.

Usage (from the repo root):
    python benchmarks/hpc/scale_sweep.py --out benchmarks/results/hpc-scale-2026-12-14
    python benchmarks/hpc/scale_sweep.py --out /tmp/smoke --smoke   # 3 tiny configs, 1 s each
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks" / "hpc" / "manifest.json"
BENCH = ROOT / "yog" / "build-release" / "bench_scale"
GENERATED = ROOT / "benchmarks" / "generated"


def key(cfg: dict) -> tuple:
    return (cfg["size"], cfg["threads"], cfg["rep"])


def write_tsv(size: str, dest: Path) -> Path:
    """Convert the workload JSON (label/actor/action/resource/expected) to bench_scale's TSV."""
    rows = json.loads((GENERATED / f"workload-common-{size}.json").read_text(encoding="utf-8"))["requests"]
    path = dest / f"workload-common-{size}.tsv"
    path.write_text("".join("\t".join((r["label"], r["actor"], r["action"], r["resource"], r["expected"])) + "\n"
                            for r in rows), encoding="utf-8")
    return path


def git_state() -> dict:
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    return {"head": head, "tracked_changes": dirty}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--smoke", action="store_true", help="3 tiny configs to test the pipeline (not a measurement)")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    design = manifest["design"]["inprocess"]
    configs = manifest["inprocess_configs"]
    duration, warmup = design["duration_s"], design["warmup_s"]
    if args.smoke:
        placement = manifest["environment"]["placement_order"]
        configs = [{"size": "small", "threads": 1, "rep": 1, "cpus": placement[:1]},
                   {"size": "large", "threads": 4, "rep": 1, "cpus": placement[:4]},
                   {"size": "medium", "threads": 80, "rep": 1, "cpus": placement[:80]}]
        duration, warmup = 1.0, 0.2

    if not BENCH.exists():
        print(f"FAIL: {BENCH} not built")
        return 1
    git = git_state()
    if git["tracked_changes"] and not args.smoke:
        print(f"FAIL: tracked files differ from HEAD; measure only registered code:\n{git['tracked_changes']}")
        return 1

    raw_dir = args.out / "raw"
    inputs = args.out / "inputs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    inputs.mkdir(parents=True, exist_ok=True)
    tsv = {s: write_tsv(s, inputs) for s in {c["size"] for c in configs}}
    out_file = raw_dir / ("inprocess-smoke.jsonl" if args.smoke else "inprocess.jsonl")

    done = {}
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("status") == "PASS":
                done[key(row)] = row
    print(f"in-process sweep: {len(configs)} configs, {len(done)} already done; "
          f"duration {duration}s + warm-up {warmup}s; HEAD {git['head'][:12]}", flush=True)

    for i, cfg in enumerate(configs, 1):
        if key(cfg) in done:
            continue
        cmd = [str(BENCH), str(GENERATED / f"common-{cfg['size']}.yog"), str(tsv[cfg["size"]]),
               "--threads", str(cfg["threads"]), "--cpus", ",".join(map(str, cfg["cpus"])),
               "--duration", str(duration), "--warmup", str(warmup),
               "--sample-every", str(design["sample_every"])]
        load_before = Path("/proc/loadavg").read_text().split()[:3]
        started = time.time()
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=duration + warmup + 120)
        load_after = Path("/proc/loadavg").read_text().split()[:3]
        row = {**{k: cfg[k] for k in ("size", "threads", "rep")}, "git_head": git["head"],
               "started_at": _dt.datetime.fromtimestamp(started, _dt.timezone.utc).isoformat(timespec="seconds"),
               "wall_s": round(time.time() - started, 2), "load_before": load_before, "load_after": load_after,
               "exit_code": proc.returncode, "stderr": proc.stderr.strip()[-2000:]}
        try:
            row["result"] = json.loads(proc.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError):
            row["result"] = None
        res = row["result"]
        ok = (proc.returncode == 0 and res is not None and res["errors"] == 0 and res["mismatches"] == 0
              and res["pin_errors"] == 0 and res["ops"] > 0 and res["threads"] == cfg["threads"])
        row["status"] = "PASS" if ok else "FAIL"
        with out_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        if ok:
            lat = res["latency_ns"]
            print(f"RUN {i}/{len(configs)} size={cfg['size']:<6} threads={cfg['threads']:>2} rep={cfg['rep']} "
                  f"ops/s={res['ops_per_s']:>12,.0f} p50={lat['p50']:>7,.0f}ns p99={lat['p99']:>8,.0f}ns "
                  f"mism=0 err=0 load={load_before[0]} PASS", flush=True)
        else:
            print(f"RUN {i}/{len(configs)} size={cfg['size']} threads={cfg['threads']} rep={cfg['rep']} "
                  f"exit={proc.returncode} FAIL\n{proc.stderr.strip()[-1500:]}", flush=True)
            print("FAIL: stopping the sweep; fix the cause and rerun to resume", flush=True)
            return 1
        done[key(cfg)] = row

    missing = [key(c) for c in configs if key(c) not in done]
    if missing:
        print(f"FAIL: {len(missing)} registered configs missing: {missing[:5]}")
        return 1
    print(f"COMPLETE: {len(configs)}/{len(configs)} in-process configs PASS -> {out_file}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
