#!/usr/bin/env python3
"""Claude Code PreToolUse hook. A speed bump only: CI and branch protection are the real control."""
import json, os, re, sys

data = json.load(sys.stdin)
tool, args = data.get("tool_name", ""), data.get("tool_input", {})
PROTECTED = re.compile(r"(^|/)(\.github|\.claude|tools/gates|tests/golden|abi)/|(^|/)(CLAUDE|AGENTS)\.md$")
BANNED = re.compile(r"--no-verify|push\s+.*(--force|-f\b)|push\s+\S+\s+(HEAD:)?main\b|gh\s+pr\s+merge|"
                    r"gh\s+api\s+.*(protection|rulesets)|git\s+config\s+.*hooksPath")
if tool == "Bash" and BANNED.search(args.get("command", "")):
    sys.exit(print("Blocked by repository rules. Open a needs-owner issue instead.", file=sys.stderr) or 2)
path = args.get("file_path", "").replace(os.sep, "/")
if tool in ("Edit", "Write", "MultiEdit") and PROTECTED.search(path):
    sys.exit(print(f"{path} is owner-only. Propose the change in a needs-owner issue.", file=sys.stderr) or 2)
