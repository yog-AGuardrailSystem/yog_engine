#!/usr/bin/env python3
"""Single-node service sweep for A3-2 (issue #53): the YOG sidecar over loopback HTTP.

For every (mode, repetition) in benchmarks/hpc/manifest.json:
  1. start ``python -m yog_platform serve`` with a signed bundle of the registered policy,
     pinned to socket 0, with the mode's engine and cache setting;
  2. wait for /healthz and confirm the bundle's policy is loaded (/v1/policy);
  3. for each registered concurrency level (in the manifest's shuffled order) run the Go
     closed-loop load generator pinned to socket 1, recording server RSS around the run;
  4. stop the server (always, even on failure).

Nothing is skipped silently: each run is appended to <out>/raw/service.jsonl as it finishes
(checkpoint/resume), one PASS/FAIL line is printed per run, the first failure stops the sweep
with exit status 1, and at the end every registered (mode, rep, concurrency) must be present.

Usage (from the repo root, toolchain environment active):
    python benchmarks/hpc/service_sweep.py --out benchmarks/results/hpc-scale-2026-12-14
    python benchmarks/hpc/service_sweep.py --out /tmp/smoke --smoke   # tiny config, not a measurement
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks" / "hpc" / "manifest.json"
GENERATED = ROOT / "benchmarks" / "generated"
RELEASE = ROOT / "yog" / "build-release"
LOADGEN_SRC = ROOT / "benchmarks" / "hpc" / "loadgen"
LOADGEN_BIN = ROOT / "benchmarks" / "results" / "bin" / "hpc-loadgen"   # gitignored build output
PORT = 18787


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """Run a setup command; any failure raises with its output (never ignored)."""
    proc = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}")
    return proc


def proc_status(pid: int, field: str) -> int:
    """VmRSS / VmHWM of a process in kB, or -1 if it is gone."""
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith(field + ":"):
                return int(line.split()[1])
    except OSError:
        pass
    return -1


def http_json(path: str, timeout: float = 2.0):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout) as resp:
        return resp.status, json.loads(resp.read() or b"{}")


def write_tsv(size: str, dest: Path) -> Path:
    rows = json.loads((GENERATED / f"workload-common-{size}.json").read_text(encoding="utf-8"))["requests"]
    path = dest / f"workload-common-{size}.tsv"
    path.write_text("".join("\t".join((r["label"], r["actor"], r["action"], r["resource"], r["expected"])) + "\n"
                            for r in rows), encoding="utf-8")
    return path


def make_bundle(work: Path, size: str) -> tuple[Path, Path]:
    """Ed25519 key + signed bundle of the registered policy, using the repo's own bundle CLI."""
    keys, policy_dir = work / "keys", work / "policy"
    policy_dir.mkdir(parents=True)
    shutil.copy(GENERATED / f"common-{size}.yog", policy_dir / "main.yog")
    py = [sys.executable, "-m", "yog_platform", "bundle"]
    run(py + ["keygen", "--out", str(keys), "--key-id", "a32"], cwd=ROOT, env=pyenv())
    bundle = work / "bundle.json"
    run(py + ["build", "--dir", str(policy_dir), "--version", "1", "--key", str(keys / "a32.secret"),
              "--key-id", "a32", "--out", str(bundle)], cwd=ROOT, env=pyenv())
    return bundle, keys / "a32.public"


def pyenv() -> dict:
    env = dict(os.environ)
    # bindings/python first so `import yog` finds the ctypes binding, not the C source folder.
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "bindings" / "python"), str(ROOT)])
    env["YOG_LIBRARY"] = str(RELEASE / "libyog.so")
    return env


# Launcher used only for the registered "nagle" mode: after the handler's normal setup (which now
# enables TCP_NODELAY), switch it back off, reproducing the sidecar as it shipped before the fix.
NAGLE_PROLOGUE = (
    "import socket, socketserver\n"
    "_setup = socketserver.StreamRequestHandler.setup\n"
    "def _setup_nagle(self):\n"
    "    _setup(self)\n"
    "    self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, False)\n"
    "socketserver.StreamRequestHandler.setup = _setup_nagle\n"
    "import sys\n"
    "from yog_platform.cli import main\n"
    "sys.exit(main(sys.argv[1:]))\n"
)


def start_server(mode: dict, bundle: Path, pub: Path, cpus: list[int], log: Path) -> subprocess.Popen:
    serve_args = ["serve", "--bundle", str(bundle), "--pub", f"a32:{pub}", "--engine", mode["engine"],
                  "--yogc", str(RELEASE / "yogc"), "--cache-ttl", str(mode["cache_ttl"]),
                  "--host", "127.0.0.1", "--port", str(PORT)]
    if mode["tcp_nodelay"]:
        launcher = [sys.executable, "-m", "yog_platform"]          # the sidecar exactly as shipped now
    else:
        launcher = [sys.executable, "-c", NAGLE_PROLOGUE]           # pre-fix behaviour, registered mode
    cmd = ["taskset", "-c", ",".join(map(str, cpus))] + launcher + serve_args
    handle = log.open("a", encoding="utf-8")
    handle.write(f"\n=== {_dt.datetime.now().isoformat(timespec='seconds')} {' '.join(cmd)}\n")
    handle.flush()
    server = subprocess.Popen(cmd, cwd=ROOT, env=pyenv(), stdout=handle, stderr=subprocess.STDOUT,
                              start_new_session=True)
    deadline = time.time() + 30
    while time.time() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"sidecar exited with {server.returncode} during start-up; see {log}")
        try:
            status, _ = http_json("/healthz")
            if status == 200:
                status, info = http_json("/v1/policy")
                if status != 200 or not info:
                    raise RuntimeError(f"sidecar healthy but /v1/policy returned {status}: {info}")
                return server
        except OSError:
            pass
        time.sleep(0.2)
    stop_server(server)
    raise RuntimeError(f"sidecar did not become healthy within 30 s; see {log}")


def stop_server(server: subprocess.Popen) -> None:
    if server.poll() is None:
        os.killpg(server.pid, signal.SIGTERM)
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL)
            server.wait()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--smoke", action="store_true", help="one rep, two concurrency levels, 2 s (not a measurement)")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    design = manifest["design"]["service"]
    env = manifest["environment"]
    modes = {m["name"]: m for m in design["modes"]}
    runs = manifest["service_configs"]
    warmup, duration = design["warmup_s"], design["duration_s"]
    if args.smoke:
        runs = [{"mode": m, "rep": 1, "concurrency_order": [1, 8]} for m in modes]
        warmup, duration = 0.5, 2.0

    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    if dirty and not args.smoke:
        print(f"FAIL: tracked files differ from HEAD; measure only registered code:\n{dirty}")
        return 1

    # Build the load generator (offline: standard library only).
    LOADGEN_BIN.parent.mkdir(parents=True, exist_ok=True)
    run(["go", "build", "-o", str(LOADGEN_BIN), "."], cwd=LOADGEN_SRC)

    raw_dir, inputs, logs = args.out / "raw", args.out / "inputs", args.out / "logs"
    for d in (raw_dir, inputs, logs):
        d.mkdir(parents=True, exist_ok=True)
    size = design["policy_size"]
    tsv = write_tsv(size, inputs)
    out_file = raw_dir / ("service-smoke.jsonl" if args.smoke else "service.jsonl")
    server_log = logs / ("sidecar-smoke.log" if args.smoke else "sidecar.log")

    done = set()
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("status") == "PASS":
                done.add((row["mode"], row["rep"], row["concurrency"]))
    total = sum(len(r["concurrency_order"]) for r in runs)
    print(f"service sweep: {total} runs ({len(done)} already done), policy {size}, "
          f"{duration}s + {warmup}s warm-up, HEAD {head[:12]}", flush=True)

    work = Path(tempfile.mkdtemp(prefix="yog-a32-"))
    try:
        bundle, pub = make_bundle(work, size)
        n = 0
        for spec in runs:
            todo = [c for c in spec["concurrency_order"] if (spec["mode"], spec["rep"], c) not in done]
            n += len(spec["concurrency_order"]) - len(todo)
            if not todo:
                continue
            mode = modes[spec["mode"]]
            server = start_server(mode, bundle, pub, env["socket0_cpus"], server_log)
            try:
                for conc in todo:
                    n += 1
                    rss_before = proc_status(server.pid, "VmRSS")
                    load_before = Path("/proc/loadavg").read_text().split()[:3]
                    started = time.time()
                    proc = subprocess.run(
                        ["taskset", "-c", ",".join(map(str, env["socket1_cpus"])), str(LOADGEN_BIN),
                         "-url", f"http://127.0.0.1:{PORT}/v1/check", "-requests", str(tsv),
                         "-workers", str(conc), "-warmup", f"{warmup}s", "-duration", f"{duration}s",
                         f"-keepalive={str(design['client_keepalive']).lower()}"],
                        capture_output=True, text=True, timeout=warmup + duration + 120)
                    row = {"mode": spec["mode"], "engine": mode["engine"], "cache_ttl": mode["cache_ttl"],
                           "tcp_nodelay": mode["tcp_nodelay"],
                           "rep": spec["rep"], "concurrency": conc, "policy_size": size, "git_head": head,
                           "started_at": _dt.datetime.fromtimestamp(started, _dt.timezone.utc).isoformat(timespec="seconds"),
                           "wall_s": round(time.time() - started, 2), "load_before": load_before,
                           "server_rss_kb_before": rss_before, "server_rss_kb_after": proc_status(server.pid, "VmRSS"),
                           "server_hwm_kb": proc_status(server.pid, "VmHWM"), "server_alive": server.poll() is None,
                           "exit_code": proc.returncode, "stderr": proc.stderr.strip()[-2000:]}
                    try:
                        row["result"] = json.loads(proc.stdout.strip().splitlines()[-1])
                    except (IndexError, json.JSONDecodeError):
                        row["result"] = None
                    res = row["result"]
                    ok = (proc.returncode == 0 and res is not None and res["errors"] == 0
                          and res["mismatches"] == 0 and res["ops"] > 0 and row["server_alive"])
                    row["status"] = "PASS" if ok else "FAIL"
                    with out_file.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(row) + "\n")
                    if not ok:
                        print(f"RUN {n}/{total} mode={spec['mode']} rep={spec['rep']} conc={conc} "
                              f"exit={proc.returncode} alive={row['server_alive']} FAIL\n{proc.stderr.strip()[-1500:]}",
                              flush=True)
                        print("FAIL: stopping the sweep; fix the cause and rerun to resume", flush=True)
                        return 1
                    lat = res["latency_ns"]
                    print(f"RUN {n}/{total} mode={spec['mode']:<15} rep={spec['rep']} conc={conc:>2} "
                          f"ops/s={res['ops_per_s']:>9,.0f} p50={lat['p50']/1e3:>8,.1f}us p99={lat['p99']/1e3:>9,.1f}us "
                          f"rss={row['server_rss_kb_after']}kB mism=0 err=0 PASS", flush=True)
                    done.add((spec["mode"], spec["rep"], conc))
            finally:
                stop_server(server)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    missing = [(r["mode"], r["rep"], c) for r in runs for c in r["concurrency_order"]
               if (r["mode"], r["rep"], c) not in done]
    if missing:
        print(f"FAIL: {len(missing)} registered runs missing: {missing[:5]}")
        return 1
    print(f"COMPLETE: {total}/{total} service runs PASS -> {out_file}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
