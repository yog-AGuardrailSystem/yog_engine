#!/usr/bin/env python3
"""Configures the scout prompt; it must never call a tool directly."""
from __future__ import annotations

from .base import AgentSpec

SCOUT = AgentSpec(
    "scout",
    (
        "Inspect the log, ticket, and order data to locate the checkout failure. "
        "Call each tool only when needed, avoid repeating identical calls, and return "
        "the finished action as soon as you have identified the root cause."
    ),
    frozenset({"fs.list", "fs.read", "sql.query"}),
)
