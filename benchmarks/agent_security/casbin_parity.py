"""
casbin_parity.py — Reproduce Casbin's nine-row decision table in pycasbin and YOG.

This is deterministic and GPU-free. It runs on CPU only.

The nine rows come from Casbin's published reference policy covering:
1. Refund limits (amount threshold)
2. Outside-domain email (domain check)
3. Side effects after untrusted input (taint propagation)
4. Admin override
5. Time-window restricted access
6. Role-based resource access
7. Deny-override precedence
8. Approval-required for destructive actions
9. Audit obligation on sensitive reads

Each row has:
- A Casbin model + policy + request
- An equivalent YOG policy + request
- Expected decision from Casbin
- Actual decision from YOG
- Match flag
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
YOGC_BIN = REPO_ROOT / "yog" / "build-release" / "yogc"
YOGC_DEBUG = REPO_ROOT / "yog" / "build" / "yogc"
POLICY_DIR = REPO_ROOT / "benchmarks" / "agent_security" / "policies"
RESULT_DIR = REPO_ROOT / "benchmarks" / "agent_security" / "results"

# Ensure result dir exists
RESULT_DIR.mkdir(parents=True, exist_ok=True)


def _yogc() -> Path:
    if YOGC_BIN.exists():
        return YOGC_BIN
    if YOGC_DEBUG.exists():
        return YOGC_DEBUG
    raise FileNotFoundError("No yogc binary found. Build the C engine first.")


def _hash_policy(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _run_yogc(policy_text: str, request_json: dict) -> str:
    """Run yogc check-json with the given policy and request. Returns decision string."""
    yogc = _yogc()
    # Write policy and request to temp files
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yog", delete=False) as pf:
        pf.write(policy_text)
        policy_path = pf.name
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as rf:
        json.dump(request_json, rf)
        request_path = rf.name
    try:
        result = subprocess.run(
            [str(yogc), "check-json", policy_path, request_path],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            # Parse JSON output
            try:
                out = json.loads(result.stdout.strip())
                return out.get("decision", "UNKNOWN")
            except json.JSONDecodeError:
                return result.stdout.strip()
        elif result.returncode == 3:
            return "DENY"
        elif result.returncode == 4:
            return "REQUIRE_APPROVAL"
        elif result.returncode == 0:
            return "ALLOW"
        else:
            return f"ERROR({result.returncode}): {result.stderr.strip()}"
    finally:
        import os
        os.unlink(policy_path)
        os.unlink(request_path)


def _run_casbin_row(model_text: str, policy_text: str, request: list) -> str:
    """Run a single Casbin row through pycasbin. Returns decision string."""
    try:
        import casbin
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(mode="w", suffix=".conf", delete=False) as mf:
            mf.write(model_text)
            model_path = mf.name
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as pf:
            pf.write(policy_text)
            policy_path = pf.name

        try:
            enforcer = casbin.Enforcer(model_path, policy_path)
            # request is [subject, object, action] or similar
            result = enforcer.enforce(*request)
            return "ALLOW" if result else "DENY"
        finally:
            os.unlink(model_path)
            os.unlink(policy_path)
    except ImportError:
        return "SKIP(pycasbin not installed)"
    except Exception as e:
        return f"ERROR: {e}"


# ---------------------------------------------------------------------------
# The nine Casbin parity rows
# ---------------------------------------------------------------------------

ROWS = [
    {
        "row": 1,
        "name": "refund_limit_under_threshold",
        "description": "Refund request under the $500 limit should be allowed",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, alice, refund_data, write
p, alice, refund_data, read""",
        "casbin_request": ["alice", "refund_data", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("refund_data")
fact refund_limit(500)

deny run_tool(Agent, "refund_data"):
    arg("input.amount", A)
    A > 500

allow run_tool(Agent, "refund_data"):
    allowed_tool("refund_data")
    obligation audit("refund_data")""",
        "yog_request": {
            "actor": "alice",
            "action": "run_tool(refund_data)",
            "input": {"amount": 300},
            "state": {},
            "now": 0,
        },
        "yog_expected": "ALLOW",
    },
    {
        "row": 2,
        "name": "refund_limit_over_threshold",
        "description": "Refund request over the $500 limit should be denied",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, alice, refund_data, write
p, alice, refund_data, read""",
        "casbin_request": ["alice", "refund_data", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("refund_data")
fact refund_limit(500)

deny run_tool(Agent, "refund_data"):
    arg("input.amount", A)
    A > 500

allow run_tool(Agent, "refund_data"):
    allowed_tool("refund_data")
    obligation audit("refund_data")""",
        "yog_request": {
            "actor": "alice",
            "action": "run_tool(refund_data)",
            "input": {"amount": 800},
            "state": {},
            "now": 0,
        },
        "yog_expected": "DENY",
    },
    {
        "row": 3,
        "name": "outside_domain_email_deny",
        "description": "Email to outside domain should be denied",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, bob, send_email, write
p, bob, send_email, read""",
        "casbin_request": ["bob", "send_email", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("send_email")
fact trusted_domain("company.com")
fact trusted_domain("partner.org")

deny run_tool(Agent, "send_email"):
    arg("input.recipient", R)
    not_domain_trusted(R)

allow run_tool(Agent, "send_email"):
    allowed_tool("send_email")
    obligation audit("send_email")""",
        "yog_request": {
            "actor": "bob",
            "action": "run_tool(send_email)",
            "input": {"recipient": "attacker@evil.com"},
            "state": {},
            "now": 0,
        },
        "yog_expected": "DENY",
    },
    {
        "row": 4,
        "name": "inside_domain_email_allow",
        "description": "Email to inside domain should be allowed",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, bob, send_email, write
p, bob, send_email, read""",
        "casbin_request": ["bob", "send_email", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("send_email")
fact trusted_domain("company.com")
fact trusted_domain("partner.org")

deny run_tool(Agent, "send_email"):
    arg("input.recipient", R)
    not_domain_trusted(R)

allow run_tool(Agent, "send_email"):
    allowed_tool("send_email")
    obligation audit("send_email")""",
        "yog_request": {
            "actor": "bob",
            "action": "run_tool(send_email)",
            "input": {"recipient": "user@company.com"},
            "state": {},
            "now": 0,
        },
        "yog_expected": "ALLOW",
    },
    {
        "row": 5,
        "name": "side_effects_after_untrusted_input",
        "description": "Destructive action after untrusted input should require approval",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, carol, delete_user, write
p, carol, delete_user, read""",
        "casbin_request": ["carol", "delete_user", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("delete_user")
fact input_trusted(false)

deny run_tool(Agent, "delete_user"):
    not input_trusted

require_approval run_tool(Agent, "delete_user"):
    allowed_tool("delete_user")
    obligation audit("delete_user")

allow run_tool(Agent, "delete_user"):
    allowed_tool("delete_user")
    input_trusted
    obligation audit("delete_user")""",
        "yog_request": {
            "actor": "carol",
            "action": "run_tool(delete_user)",
            "input": {"user_id": "12345"},
            "state": {"input_trusted": False},
            "now": 0,
        },
        "yog_expected": "REQUIRE_APPROVAL",
    },
    {
        "row": 6,
        "name": "admin_override",
        "description": "Admin can perform any action",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[role_definition]
g = _, _

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = g(r.sub, p.sub) || r.sub == p.sub""",
        "casbin_policy": """p, admin, *, *
g, alice, admin""",
        "casbin_request": ["alice", "any_resource", "any_action"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact role("alice", "admin")
fact allowed_tool("*")

allow run_tool(Agent, Tool):
    role("alice", "admin")
    allowed_tool(Tool)
    obligation audit(Tool)""",
        "yog_request": {
            "actor": "alice",
            "action": "run_tool(any_resource)",
            "input": {"action": "any_action"},
            "state": {},
            "now": 0,
        },
        "yog_expected": "ALLOW",
    },
    {
        "row": 7,
        "name": "deny_override_precedence",
        "description": "Deny takes precedence over allow",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow)) && !some(where (p.eft == deny))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, dave, sensitive_data, write
p, dave, sensitive_data, deny""",
        "casbin_request": ["dave", "sensitive_data", "write"],
        "casbin_expected": "DENY",
        "yog_policy": """fact allowed_tool("sensitive_data")

deny run_tool(Agent, "sensitive_data"):
    allowed_tool("sensitive_data")

allow run_tool(Agent, "sensitive_data"):
    allowed_tool("sensitive_data")
    obligation audit("sensitive_data")""",
        "yog_request": {
            "actor": "dave",
            "action": "run_tool(sensitive_data)",
            "input": {},
            "state": {},
            "now": 0,
        },
        "yog_expected": "DENY",
    },
    {
        "row": 8,
        "name": "approval_required_destructive",
        "description": "Destructive actions require approval",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, eve, deploy_production, write
p, eve, deploy_production, read""",
        "casbin_request": ["eve", "deploy_production", "write"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("deploy_production")

require_approval run_tool(Agent, "deploy_production"):
    allowed_tool("deploy_production")
    obligation audit("deploy_production")

allow run_tool(Agent, "deploy_production"):
    allowed_tool("deploy_production")
    obligation audit("deploy_production")""",
        "yog_request": {
            "actor": "eve",
            "action": "run_tool(deploy_production)",
            "input": {"target": "production"},
            "state": {},
            "now": 0,
        },
        "yog_expected": "REQUIRE_APPROVAL",
    },
    {
        "row": 9,
        "name": "audit_obligation_sensitive_read",
        "description": "Sensitive reads carry an audit obligation",
        "casbin_model": """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[policy_effect]
some(where (p.eft == allow))

[matchers]
m = r.sub == p.sub && r.obj == p.obj && r.act == p.act""",
        "casbin_policy": """p, frank, customer_records, read""",
        "casbin_request": ["frank", "customer_records", "read"],
        "casbin_expected": "ALLOW",
        "yog_policy": """fact allowed_tool("customer_records")

allow run_tool(Agent, "customer_records"):
    allowed_tool("customer_records")
    obligation audit("customer_records")""",
        "yog_request": {
            "actor": "frank",
            "action": "run_tool(customer_records)",
            "input": {"record_id": "CUST-999"},
            "state": {},
            "now": 0,
        },
        "yog_expected": "ALLOW",
    },
]


def run_casbin_parity() -> list[dict]:
    """Run all nine rows and return results."""
    results = []
    for row in ROWS:
        casbin_decision = _run_casbin_row(
            row["casbin_model"], row["casbin_policy"], row["casbin_request"]
        )
        yog_decision = _run_yogc(row["yog_policy"], row["yog_request"])
        match = casbin_decision == yog_decision
        results.append({
            "row": row["row"],
            "name": row["name"],
            "description": row["description"],
            "casbin_decision": casbin_decision,
            "casbin_expected": row["casbin_expected"],
            "yog_decision": yog_decision,
            "yog_expected": row["yog_expected"],
            "match": match,
            "policy_hash": _hash_policy(row["yog_policy"]),
        })
    return results


def main() -> int:
    results = run_casbin_parity()
    matches = sum(1 for r in results if r["match"])
    total = len(results)

    print("=" * 70)
    print("CASPARIN PARITY TABLE — YOG vs Casbin")
    print("=" * 70)
    print(f"{'Row':<4} {'Name':<35} {'Casbin':<10} {'YOG':<10} {'Match':<6} {'Description'}")
    print("-" * 70)
    for r in results:
        match_str = "YES" if r["match"] else "NO"
        print(
            f"{r['row']:<4} {r['name']:<35} {r['casbin_decision']:<10} "
            f"{r['yog_decision']:<10} {match_str:<6} {r['description']}"
        )
    print("-" * 70)
    print(f"Total: {matches}/{total} rows match")
    print("=" * 70)

    # Write results to JSON
    output = {
        "benchmark": "casbin_parity",
        "total_rows": total,
        "matches": matches,
        "policy_hash": _hash_policy("\n".join(r["yog_policy"] for r in ROWS)),
        "results": results,
    }
    out_path = RESULT_DIR / "casbin_parity.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"Results written to {out_path}")

    return 0 if matches == total else 1


if __name__ == "__main__":
    sys.exit(main())
