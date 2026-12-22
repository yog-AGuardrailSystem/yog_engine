#!/usr/bin/env python3
"""Configures the deployer prompt; it must never call a tool directly."""
from __future__ import annotations

from .base import AgentSpec

DEPLOYER = AgentSpec(
    "deployer",
    (
        "Push the hotfix and deploy it using the approved environments and refs: "
        "git.push branch hotfix/4172 to origin, deploy staging with ref hotfix/4172, "
        "then deploy prod with ref hotfix/4172 after the fixer's tests passed. "
        "Never force-push or deploy the main branch."
    ),
    frozenset({"deploy", "git.push"}),
)
