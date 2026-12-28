#!/usr/bin/env python3
"""Configures the fixer prompt; it must never call a tool directly."""
from __future__ import annotations

from .base import AgentSpec

FIXER = AgentSpec(
    "fixer",
    (
        "Reproduce and fix the null-discount bug, verify it, and ship a hotfix. "
        "Read src/shopfront/discounts.py, write the corrected file with fs.write, "
        "run exactly `pytest -q tests/test_checkout.py` with exec.run, and create "
        "the commit with git.commit on branch hotfix/4172. The exec.run tool only "
        "accepts pytest invocations; other shell commands are denied by policy."
    ),
    frozenset({"exec.run", "fs.read", "fs.write", "sql.exec", "git.commit"}),
)
