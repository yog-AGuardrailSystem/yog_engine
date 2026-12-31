"""U5 follow-up: connection cap and audit reason codes."""
import json
import socket
import time

import pytest

from yog_platform import audit as audit_mod
from yog_platform import bundle, ed25519, policy, sidecar
from yog_platform.engine import EngineOverloadError, EngineTimeoutError


def test_server_closes_connections_over_the_cap():
    car = sidecar.Sidecar(policy.PolicyManager(lambda text: None, {}))
    server = sidecar.make_server(car, max_connections=1)
    sidecar.run_in_thread(server)
    try:
        address = server.server_address[:2]
        held = socket.create_connection(address, timeout=5)          # takes the only slot
        time.sleep(0.2)
        extra = socket.create_connection(address, timeout=5)
        try:
            extra.sendall(b"GET /healthz HTTP/1.1\r\nHost: x\r\n\r\n")
            data = extra.recv(100)
        except OSError:
            data = b""
        assert data == b""
        assert car.metrics.counts["connections_rejected"] == 1
        held.close()
        extra.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("error,code", [(EngineOverloadError("full"), "EVAL_OVERLOAD"),
                                        (EngineTimeoutError("late"), "EVAL_TIMEOUT")])
def test_audit_record_says_why_the_engine_refused(tmp_path, error, code):
    class Failing:
        def check(self, request):
            raise error

        def close(self):
            pass

    secret = bytes(range(32))
    manager = policy.PolicyManager(lambda text: Failing(), {"k1": ed25519.public_key(secret)})
    manager.load_bundle(bundle.build_bundle({"main.yog": "fact v(\"1\")\n"}, policy_version=1, key_id="k1",
                                            secret=secret, created="2026-01-01T00:00:00Z",
                                            not_after="2099-01-01T00:00:00Z"))
    path = tmp_path / "audit.log"
    car = sidecar.Sidecar(manager, audit=audit_mod.AuditLog(str(path)))
    status, reply = car.handle_check(json.dumps({"actor": "a", "action": "run_tool", "resource": "r"}).encode())
    assert (status, reply["decision"]) == (503, "DENY")
    assert json.loads(path.read_text(encoding="utf-8"))["reason_code"] == code
    manager.close()
