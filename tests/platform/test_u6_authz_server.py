"""U6: the loopback authorization service.  The reference interpreter stands in for yogc (wiring only)."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from yog_platform import audit as audit_mod
from yog_platform import bundle, ed25519, policy
from yog_platform.authz_server import AuthzService, make_authz_server
from yog_platform.pdp import ReferencePDP
from yog_platform.sidecar import Sidecar

SECRET = bytes(range(32))
TOKEN = "t" * 40
POLICY = """version 2
input arg(text, any)
input has_scope(text, text)

allow run_tool(A, "fs__read"):
    has_scope(A, "tenant:acme")
    obligation max_output_bytes(5)

require_approval run_tool(A, "fs__deploy"):
    true == true
"""


@pytest.fixture
def service(tmp_path):
    manager = policy.PolicyManager(ReferencePDP, {"k1": ed25519.public_key(SECRET)})
    manager.load_bundle(bundle.build_bundle({"main.yog": POLICY}, policy_version=1, key_id="k1", secret=SECRET,
                                            created="2026-01-01T00:00:00Z", not_after="2099-01-01T00:00:00Z"))
    yield AuthzService(Sidecar(manager, audit=audit_mod.AuditLog(str(tmp_path / "audit.log"))))
    manager.close()


def ask(service, tool="fs__read", tenant="acme", actor="alice", arguments=None):
    return service.authorize({"actor": actor, "tool": tool, "tenant": tenant, "scopes": [],
                              "arguments": arguments or {}})


def test_identity_comes_from_the_caller_not_the_arguments(service):
    assert ask(service)["status"] == "allowed"
    assert ask(service, tenant=None, arguments={"tenant": "acme", "scopes": ["tenant:acme"]})["status"] == "denied"


def test_output_obligation_is_applied_once_and_only_for_the_same_actor(service):
    verdict = ask(service)
    assert verdict["restrict_output"] and verdict["call_id"]
    done = {"call_id": verdict["call_id"], "actor": "mallory", "text": "0123456789"}
    assert service.complete(done)["status"] == "denied"
    done["actor"] = "alice"
    assert service.complete(done) == {"status": "allowed", "text": "01234 [truncated by policy]"}
    assert service.complete(done)["status"] == "denied"


def test_approval_is_reported_and_the_actor_is_audited(service, tmp_path):
    verdict = ask(service, tool="fs__deploy")
    assert verdict["status"] == "approval_required" and verdict["approval"]["approval_id"]
    records = [json.loads(line) for line in (tmp_path / "audit.log").read_text(encoding="utf-8").splitlines()]
    assert any(r.get("kind") == "authz" and r["actor"] == "alice" and r["tool"] == "fs__deploy" for r in records)


def test_visible_lists_only_tools_the_policy_could_allow(service):
    assert service.visible({"actor": "alice", "tools": ["fs__read", "fs__rm"]}) == {"tools": ["fs__read"]}


def test_malformed_requests_are_refused(service):
    assert service.authorize({"actor": "", "tool": "fs__read", "arguments": {}})["status"] == "denied"
    assert service.authorize({"actor": "a", "tool": "fs__read", "arguments": []})["status"] == "denied"


def test_http_requires_the_token_and_loopback(service):
    with pytest.raises(ValueError):
        make_authz_server(service, TOKEN, host="0.0.0.0")
    with pytest.raises(ValueError):
        make_authz_server(service, "short")
    server = make_authz_server(service, TOKEN)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{server.server_address[1]}/v1/authorize"
    body = json.dumps({"actor": "alice", "tool": "fs__read", "tenant": "acme", "arguments": {}}).encode()
    try:
        with pytest.raises(urllib.error.HTTPError) as refused:
            opener.open(urllib.request.Request(url, data=body), timeout=5)
        assert refused.value.code == 401
        headers = {"Authorization": f"Bearer {TOKEN}"}
        with opener.open(urllib.request.Request(url, data=body, headers=headers), timeout=5) as reply:
            assert json.load(reply)["status"] == "allowed"
    finally:
        server.shutdown()
        server.server_close()
