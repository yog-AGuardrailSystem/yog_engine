"""
run_agent_security.py — Orchestrator for YOG agent security benchmarks.

Run order:
1. preflight.py — validate everything before any GPU/long run
2. casbin_parity.py — deterministic Casbin nine-row table (CPU only)
3. bench_corp.py — deterministic Bench-Corp scripted traces (CPU only)

AgentThreatBench (live model, GPU needed) is NOT run here.
Run that tomorrow on the workstation.

Usage:
    python benchmarks/agent_security/run_agent_security.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def run(module: str, args: list[str] | None = None) -> int:
    """Run a Python module and return its exit code."""
    cmd = [sys.executable, "-m", module]
    if args:
        cmd.extend(args)
    print(f"\n{'='*70}")
    print(f"RUNNING: {module}")
    print(f"{'='*70}")
    result = subprocess.run(cmd, cwd=SCRIPT_DIR.parents[2])
    return result.returncode


def main() -> int:
    print("YOG Agent Security Benchmark Orchestrator")
    print("=" * 70)
    print("This runs CPU-only benchmarks. No GPU, no model, no API keys needed.")
    print()

    # Step 1: Pre-flight check
    rc = run("benchmarks.agent_security.preflight")
    if rc != 0:
        print("\nPRE-FLIGHT FAILED. Aborting. Fix the errors above before proceeding.")
        return rc

    print("\nPre-flight passed. Proceeding to CPU benchmarks...")

    # Step 2: Casbin parity table
    rc = run("benchmarks.agent_security.casbin_parity")
    if rc != 0:
        print("\nCasbin parity completed with mismatches. Review results/")
        # Don't abort — mismatches are informative

    # Step 3: Bench-Corp scripted traces
    rc = run("benchmarks.agent_security.bench_corp")
    if rc != 0:
        print("\nBench-Corp completed with failures. Review results/")
        # Don't abort — gaps are expected and published

    print("\n" + "=" * 70)
    print("CPU benchmarks complete. Results in benchmarks/agent_security/results/")
    print("Next: run AgentThreatBench on the workstation tomorrow (GPU needed).")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
