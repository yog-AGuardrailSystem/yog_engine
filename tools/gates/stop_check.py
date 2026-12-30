#!/usr/bin/env python3
"""SubagentStop hook for engineers: do not finish without committed work and passing evidence."""
import json, pathlib, subprocess, sys

data = json.load(sys.stdin)
if data.get("stop_hook_active"):
    sys.exit(0)  # never loop; CI still enforces the gate
cwd = data.get("cwd") or "."
git = lambda *a: subprocess.check_output(["git", "-C", cwd, *a], text=True).strip()
root, sha = pathlib.Path(git("rev-parse", "--show-toplevel")), git("rev-parse", "HEAD")
for f in (root / "evidence").glob(f"verify-*-{sha}.json"):
    if json.loads(f.read_text()).get("passed"):
        sys.exit(0)
print("No passing evidence for HEAD. Commit, run `python tools/gates/verify.py quick`, "
      "or report BLOCKED with the failing output.", file=sys.stderr)
sys.exit(2)
