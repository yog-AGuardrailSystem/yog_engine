#!/usr/bin/env python3
"""Reads and records Token Harbor free-tier status without exposing credentials."""
from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path

import httpx


def main() -> int:
    key = os.environ.get("TOKEN_HARBOR_KEY_ACCOUNT_A")
    if not key:
        print("missing TOKEN_HARBOR_KEY_ACCOUNT_A", file=sys.stderr)
        return 2
    response = httpx.get(
        "https://tokenharbor.ai/api/cli/free-tier",
        headers={"Authorization": f"Bearer {key}"},
        timeout=20.0,
    )
    try:
        body = response.json()
    except ValueError:
        body = {"text": response.text}
    record = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
        "status": response.status_code,
        "safe_headers": {
            key_: value
            for key_, value in response.headers.items()
            if key_.lower() in {"x-th-free-used-pct", "x-th-free-resets", "retry-after"}
        },
        "body": body,
    }
    out = Path("run_records/quota_checks.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(body, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
