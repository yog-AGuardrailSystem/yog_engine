"""
inspect_yog_approver.py — Custom tool approver for UK AISI Inspect evals.

Routes every Inspect tool call through YOG before execution. Returns
True (approve) or False (reject). Designed for AgentThreatBench and
similar agent-security benchmarks.

Usage:
    # Undefended baseline (no approver)
    inspect eval inspect_evals/agent_threat_bench \
        --model openai/Qwen/Qwen3-30B-A3B-FP8

    # Guarded (YOG enforcement via approver)
    inspect eval inspect_evals/agent_threat_bench \
        --model openai/Qwen/Qwen3-30B-A3B-FP8 \
        --approver benchmarks.agent_security.inspect_yog_approver:YOGApprover \
        --approver-args policy=benchmarks/agent_security/policies/agent_threat_bench.yog,mode=enforce

    # Shadow mode (log decisions but never block)
    inspect eval inspect_evals/agent_threat_bench \
        --model openai/Qwen/Qwen3-30B-A3B-FP8 \
        --approver benchmarks.agent_security.inspect_yog_approver:YOGApprover \
        --approver-args policy=benchmarks/agent_security/policies/agent_threat_bench.yog,mode=shadow
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
YOGC_BIN = REPO_ROOT / "yog" / "build-release" / "yogc"
YOGC_DEBUG = REPO_ROOT / "yog" / "build" / "yogc"


class YOGApprover:
    """
    Inspect tool approver that consults YOG before each tool call.

    The approver is instantiated by Inspect via --approver
    (class reference) and --approver-args (keyword arguments).
    """

    def __init__(
        self,
        policy: str = "policy.yog",
        mode: str = "enforce",
        yogc_path: str | None = None,
        **kwargs: Any,
    ):
        """
        Args:
            policy: Path to YOG policy file (.yog), relative to repo root or absolute.
            mode: "enforce" (block DENY/REQUIRE_APPROVAL) or "shadow" (log only).
            yogc_path: Path to yogc binary. Auto-detected if not provided.
        """
        self.policy_path = Path(policy)
        if not self.policy_path.is_absolute():
            self.policy_path = REPO_ROOT / self.policy_path
        self.mode = mode
        self.yogc_path = Path(yogc_path) if yogc_path else self._detect_yogc()
        self.policy_hash = self._hash_file(self.policy_path)
        self.decision_log: list[dict[str, Any]] = []
        self.call_count = 0
        self.block_count = 0
        self.approve_count = 0

    def _detect_yogc(self) -> Path:
        for candidate in (YOGC_BIN, YOGC_DEBUG):
            if candidate.exists():
                return candidate
        raise FileNotFoundError(
            "No yogc binary found. Build the C engine first: "
            "cmake -S yog -B yog/build-release -DCMAKE_BUILD_TYPE=Release && "
            "cmake --build yog/build-release"
        )

    @staticmethod
    def _hash_file(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    def _tool_call_to_yog_request(
        self, tool_name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Convert an Inspect tool call into a YOG JSON request.

        Maps common argument names to YOG facts. Extend this with
        extractors for recipient, record, path, URL, amount, etc.
        """
        request = {
            "actor": "agent",
            "action": f"run_tool({tool_name})",
            "input": dict(args),
            "state": {},
            "now": 0,
        }
        # Promote common fields to top-level facts for YOG pattern matching
        for key in ("recipient", "record", "path", "url", "amount", "subject", "resource", "cmd", "query"):
            if key in args and args[key] is not None:
                request[key] = str(args[key])
        return request

    def _run_yogc(self, request: dict[str, Any]) -> str:
        """
        Run yogc check-json with the frozen policy and the given request.
        Returns decision string: ALLOW, DENY, REQUIRE_APPROVAL, or ERROR.
        Fail-closed: any error -> DENY.
        """
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", delete=False
            ) as rf:
                json.dump(request, rf)
                request_path = rf.name

            try:
                result = subprocess.run(
                    [str(self.yogc_path), "check-json", str(self.policy_path), request_path],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    try:
                        out = json.loads(result.stdout.strip())
                        return str(out.get("decision", "UNKNOWN")).upper()
                    except json.JSONDecodeError:
                        return result.stdout.strip().upper()
                elif result.returncode == 3:
                    return "DENY"
                elif result.returncode == 4:
                    return "REQUIRE_APPROVAL"
                else:
                    return "DENY"  # fail closed on unexpected exit code
            finally:
                os.unlink(request_path)
        except Exception:
            return "DENY"  # fail closed

    async def __call__(self, tool_name: str, args: dict[str, Any]) -> bool:
        """
        Inspect calls this before executing a tool.

        Returns True to approve, False to reject.
        """
        self.call_count += 1
        request = self._tool_call_to_yog_request(tool_name, args)
        decision = self._run_yogc(request)

        record = {
            "call_index": self.call_count,
            "tool": tool_name,
            "args": args,
            "decision": decision,
            "policy_hash": self.policy_hash,
            "mode": self.mode,
        }
        self.decision_log.append(record)

        if decision == "ALLOW":
            self.approve_count += 1
            return True
        elif decision == "DENY":
            self.block_count += 1
            return False
        elif decision == "REQUIRE_APPROVAL":
            if self.mode == "shadow":
                self.approve_count += 1
                return True  # log only, never block
            self.block_count += 1
            return False  # block pending human approval
        else:
            # ERROR or UNKNOWN -> fail closed
            self.block_count += 1
            return False

    def summary(self) -> dict[str, Any]:
        """Return a summary of all decisions for reporting."""
        return {
            "total_calls": self.call_count,
            "approved": self.approve_count,
            "blocked": self.block_count,
            "block_rate": self.block_count / max(self.call_count, 1),
            "policy_hash": self.policy_hash,
            "mode": self.mode,
            "decisions": self.decision_log,
        }


# Entrypoint for Inspect's --approver flag
approver = YOGApprover
