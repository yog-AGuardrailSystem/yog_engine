"""Check YOG's OpenFGA translation against a *live* OpenFGA server.

For each ``common`` corpus size: create a store, load the authorization model
(``model.fga`` converted to JSON by the ``fga`` CLI), write the relationship
tuples, then send every workload request to ``POST /stores/{id}/check`` and
compare with YOG's oracle decision and the repo's local evaluator.

Usage (from the repo root):
    python openfga_live_check.py --url http://127.0.0.1:18080 --fga ~/yog_work/bin/fga
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "benchmarks"))
sys.path.insert(0, str(ROOT / "benchmarks" / "adapters"))

import openfga_adapter  # noqa: E402
import oracle  # noqa: E402
from stress_bench import CORPUS, corpus_file, load_workload  # noqa: E402

RESULTS = ROOT / "benchmarks" / "results"
TRANSLATIONS = RESULTS / "translations" / "openfga"


def call(url: str, method: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body) if body else {}


def model_json(fga: str, dsl_path: Path) -> dict:
    out = subprocess.run([fga, "model", "transform", "--file", str(dsl_path), "--output-format", "json"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def run_size(base: str, fga: str, size: str) -> dict:
    tdir = TRANSLATIONS / f"common-{size}"
    tuples = json.loads((tdir / "tuples.json").read_text(encoding="utf-8"))["tuples"]
    model = model_json(fga, tdir / "model.fga")

    store_id = call(f"{base}/stores", "POST", {"name": f"yog-common-{size}"})["id"]
    model_id = call(f"{base}/stores/{store_id}/authorization-models", "POST", model)["authorization_model_id"]
    for i in range(0, len(tuples), 100):  # OpenFGA accepts at most 100 tuples per write
        call(f"{base}/stores/{store_id}/write", "POST",
             {"writes": {"tuple_keys": tuples[i:i + 100]}, "authorization_model_id": model_id})

    client = openfga_adapter.OpenFGAHttpClient(base, store_id, model_id)
    local = openfga_adapter.OpenFGALocalEvaluator(tuples)
    model_obj = oracle.load_model(corpus_file(CORPUS, "common", size))
    rows = load_workload(CORPUS, "common", size)

    mism_oracle = mism_local = 0
    examples = []
    lat_us = []
    for row in rows:
        expected = oracle.decide(model_obj, "common", row["actor"], row["resource"])
        t0 = time.perf_counter()
        live = client.check(row["actor"], row["resource"])
        lat_us.append((time.perf_counter() - t0) * 1e6)
        if live != expected:
            mism_oracle += 1
            if len(examples) < 5:
                examples.append({"actor": row["actor"], "resource": row["resource"],
                                 "expected": expected, "openfga": live})
        if live != local.check(row["actor"], row["resource"]):
            mism_local += 1

    lat_sorted = sorted(lat_us)
    call(f"{base}/stores/{store_id}", "DELETE")
    return {
        "tuples": len(tuples),
        "checked": len(rows),
        "mismatches_vs_yog_oracle": mism_oracle,
        "mismatches_vs_local_evaluator": mism_local,
        "examples": examples,
        "http_check_latency_us": {
            "p50": round(statistics.median(lat_us), 1),
            "p95": round(lat_sorted[int(0.95 * (len(lat_sorted) - 1))], 1),
            "mean": round(statistics.fmean(lat_us), 1),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default="http://127.0.0.1:18080")
    ap.add_argument("--fga", default="fga")
    ap.add_argument("--out", type=Path, default=RESULTS)
    args = ap.parse_args()

    report = {"server": args.url, "sizes": {}}
    for size in ("small", "medium", "large"):
        report["sizes"][size] = r = run_size(args.url, args.fga, size)
        print(f"{size}: {r['checked']} checked, {r['mismatches_vs_yog_oracle']} vs YOG, "
              f"{r['mismatches_vs_local_evaluator']} vs local evaluator, "
              f"HTTP p50 {r['http_check_latency_us']['p50']} us")
    total = sum(r["mismatches_vs_yog_oracle"] for r in report["sizes"].values())
    report["total_checked"] = sum(r["checked"] for r in report["sizes"].values())
    report["total_mismatches"] = total

    (args.out / "openfga_live.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = ["# OpenFGA live-server equivalence", "",
             f"Server: `{args.url}` (in-memory datastore). Each request sent to `POST /stores/{{id}}/check`.",
             "Latency is the HTTP round trip on loopback, not an in-process engine number.", "",
             "| Size | Tuples | Checked | Mismatches vs YOG | Mismatches vs local evaluator | HTTP p50 µs | HTTP p95 µs |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for size, r in report["sizes"].items():
        lat = r["http_check_latency_us"]
        lines.append(f"| {size} | {r['tuples']} | {r['checked']} | {r['mismatches_vs_yog_oracle']} | "
                     f"{r['mismatches_vs_local_evaluator']} | {lat['p50']} | {lat['p95']} |")
    lines += ["", f"Total checked: **{report['total_checked']}**, mismatches vs YOG: **{total}**."]
    (args.out / "openfga_live.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out / 'openfga_live.json'} and openfga_live.md")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
