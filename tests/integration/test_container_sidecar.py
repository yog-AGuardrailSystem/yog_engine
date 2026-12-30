"""Container smoke test for the real C-engine sidecar."""
from __future__ import annotations

import datetime as dt
import ipaddress
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

requests = pytest.importorskip("requests")

from yog_platform.audit import AuditError, verify

from _support import ROOT, write_signed_bundle

IMAGE = "yog-sidecar:pilot-integration"


def docker_available() -> bool:
    try:
        probe = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return False
    return probe.returncode == 0


pytestmark = pytest.mark.skipif(not docker_available(), reason="Docker daemon is unavailable")


def docker(*arguments: str, timeout: int = 120) -> str:
    completed = subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if completed.returncode != 0:
        raise AssertionError(
            f"docker {' '.join(arguments)} failed ({completed.returncode})\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    return completed.stdout.strip()


def check_request(session, base_url: str, resource: str, arguments: dict) -> dict:
    response = session.post(
        base_url + "/v1/check",
        json={
            "actor": "pilot-agent",
            "action": "run_tool",
            "resource": resource,
            "args": {"input": arguments},
            "env": {},
            "now": 1_700_000_000,
        },
        timeout=3,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _write_test_tls(directory: Path) -> tuple[Path, Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "yog-smoke-ca")])
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=True, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    srv_key = ec.generate_private_key(ec.SECP256R1())
    srv_cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")]))
        .issuer_name(ca_subject)
        .public_key(srv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=1))
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(srv_key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    ca_path = directory / "ca.crt"
    cert_path = directory / "tls.crt"
    key_path = directory / "tls.key"
    ca_path.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    cert_path.write_bytes(srv_cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        srv_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    return ca_path, cert_path, key_path


def test_container_sidecar_smoke(tmp_path):
    bundle = write_signed_bundle(tmp_path / "bundle")
    policy_dir = bundle.path.parent
    keys_dir = tmp_path / "keys"
    keys_dir.mkdir()
    (keys_dir / "main.pub").write_text(bundle.public_key.hex() + "\n", encoding="ascii")
    audit_dir = tmp_path / "audit"
    audit_dir.mkdir()
    audit_dir.chmod(0o777)
    ca_path, cert_path, key_path = _write_test_tls(tmp_path / "tls")
    auth_dir = tmp_path / "auth"
    auth_dir.mkdir()
    admin_token = f"smoke-{uuid.uuid4().hex}"
    (auth_dir / "tokens.json").write_text(
        json.dumps([{"id": "smoke", "token": admin_token, "scopes": ["admin:read", "admin:reload", "metrics:read"]}]),
        encoding="utf-8",
    )
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    name = f"yog-sidecar-pilot-{uuid.uuid4().hex}"
    session = requests.Session()
    session.trust_env = False
    session.verify = str(ca_path)
    try:
        docker(
            "build",
            "--file",
            str(ROOT / "deploy" / "Dockerfile"),
            "--tag",
            IMAGE,
            str(ROOT),
            timeout=600,
        )
        docker(
            "run",
            "--detach",
            "--name",
            name,
            "--user",
            "10001:10001",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m,mode=1777",
            "--publish",
            "127.0.0.1::8787",
            "--volume",
            f"{policy_dir.as_posix()}:/policy:ro",
            "--volume",
            f"{keys_dir.as_posix()}:/keys:ro",
            "--volume",
            f"{(tmp_path / 'tls').as_posix()}:/tls:ro",
            "--volume",
            f"{auth_dir.as_posix()}:/auth:ro",
            "--volume",
            f"{audit_dir.as_posix()}:/audit",
            IMAGE,
            "--tls-cert",
            "/tls/tls.crt",
            "--tls-key",
            "/tls/tls.key",
            "--admin-token-file",
            "/auth/tokens.json",
        )

        inspected = json.loads(docker("inspect", name))[0]
        assert inspected["Config"]["User"] == "10001:10001"
        assert inspected["HostConfig"]["ReadonlyRootfs"] is True
        assert "/tmp" in inspected["HostConfig"]["Tmpfs"]
        docker(
            "exec",
            name,
            "python",
            "-c",
            "import os, tempfile; assert os.getuid() == 10001; "
            "f = tempfile.NamedTemporaryFile(dir='/tmp'); f.write(b'ok'); f.close()",
        )

        mapping = docker("port", name, "8787/tcp")
        host, port = mapping.rsplit(":", 1)
        base_url = f"https://{host}:{port}"
        deadline = time.monotonic() + 45
        while True:
            try:
                health = session.get(base_url + "/healthz", timeout=1)
                if health.status_code == 200:
                    assert health.json() == {"ok": True}
                    break
            except requests.RequestException:
                pass
            if time.monotonic() >= deadline:
                logs = docker("logs", name)
                raise AssertionError(f"sidecar did not become healthy\n{logs}")
            time.sleep(0.1)

        assert session.get(base_url + "/v1/policy", timeout=3).status_code == 401
        policy = session.get(base_url + "/v1/policy", headers=admin_headers, timeout=3)
        assert policy.status_code == 200
        assert policy.json()["policy_version"] == 1
        assert policy.json()["policy_hash"] == bundle.policy_hash

        allowed = check_request(session, base_url, "read_file", {"path": "/work/report.txt"})
        denied = check_request(session, base_url, "read_file", {"path": "/etc/passwd"})
        approval = check_request(session, base_url, "deploy", {"target": "prod"})
        assert allowed["decision"] == "ALLOW"
        assert allowed["obligations"] == [{"name": "max_output_bytes", "args": [24]}]
        assert denied["decision"] == "DENY"
        assert approval["decision"] == "REQUIRE_APPROVAL"
        assert {item["policy_hash"] for item in (allowed, denied, approval)} == {bundle.policy_hash}

        metrics = session.get(base_url + "/metrics", headers=admin_headers, timeout=3)
        assert metrics.status_code == 200
        for expected in (
            "yog_requests_total 3",
            "yog_decisions_allow_total 1",
            "yog_decisions_deny_total 1",
            "yog_decisions_require_approval_total 1",
            "yog_audit_records 3",
            "yog_policy_loaded 1",
        ):
            assert expected in metrics.text

        audit_path = audit_dir / "audit.log"
        count, last_hash = verify(str(audit_path))
        assert count == 3 and len(last_hash) == 64
        lines = audit_path.read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in lines]
        assert [record["decision"] for record in records] == ["ALLOW", "DENY", "REQUIRE_APPROVAL"]
        assert records[0]["prev_hash"] == "0" * 64
        assert records[1]["prev_hash"] == records[0]["hash"]
        assert records[2]["prev_hash"] == records[1]["hash"]
        assert "/work/report.txt" not in audit_path.read_text(encoding="utf-8")

        tampered = tmp_path / "tampered-audit.log"
        records[0]["decision"] = "DENY"
        tampered.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
        with pytest.raises(AuditError):
            verify(str(tampered))
    except Exception:
        try:
            sys.stderr.write(docker("logs", name) + "\n")
        except Exception:
            pass
        raise
    finally:
        session.close()
        subprocess.run(
            ["docker", "rm", "--force", name],
            capture_output=True,
            text=True,
            timeout=30,
        )
