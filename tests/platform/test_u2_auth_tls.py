"""Security and transport tests for U2: admin/reload auth, scoped tokens, TLS 1.2/1.3, and mTLS."""
from __future__ import annotations

import datetime as dt
import http.client
import json
import os
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from yog_platform import bundle, ed25519
from yog_platform.auth import (
    SCOPE_ADMIN_READ,
    SCOPE_CHECK,
    SCOPE_METRICS_READ,
    SCOPE_RELOAD,
    AuthConfig,
    AuthConfigError,
    TlsConfig,
    TokenEntry,
    validate_startup_security,
)
from yog_platform.pdp import ReferencePDP
from yog_platform.policy import PolicyManager
from yog_platform.sidecar import Sidecar, make_server, run_in_thread

ROOT = Path(__file__).resolve().parents[2]
POLICY_V1 = """version 2
input arg(text, any)

allow run_tool(A, "read_file"):
    arg("input.path", P)
    under(P, "/work")
"""
POLICY_V2 = """version 2
input arg(text, any)

allow run_tool(A, "read_file"):
    arg("input.path", P)
    under(P, "/safe")
"""


def _make_bundle(text: str, *, version: int = 1, secret: bytes | None = None) -> tuple[dict, bytes]:
    sec = secret or os.urandom(32)
    pub = ed25519.public_key(sec)
    doc = bundle.build_bundle(
        {"main.yog": text},
        policy_version=version,
        key_id="k1",
        secret=sec,
        created="2026-01-01T00:00:00Z",
        not_after="2099-01-01T00:00:00Z",
    )
    return doc, pub


def _make_ca_and_certs(tmp_path: Path, *, ca_name: str = "test-ca", client_cn: str = "admin-client"):
    now = dt.datetime.now(dt.timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, ca_name)])
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=2))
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

    def _issue(cn: str, eku: ExtendedKeyUsageOID, san_ip: bool = False):
        key = ec.generate_private_key(ec.SECP256R1())
        builder = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)]))
            .issuer_name(ca_subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5))
            .not_valid_after(now + dt.timedelta(days=1))
            .add_extension(x509.ExtendedKeyUsage([eku]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        )
        if san_ip:
            import ipaddress
            builder = builder.add_extension(
                x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                critical=False,
            )
        else:
            builder = builder.add_extension(
                x509.SubjectAlternativeName([x509.DNSName(cn)]),
                critical=False,
            )
        cert = builder.sign(ca_key, hashes.SHA256())
        return key, cert

    ca_path = tmp_path / f"{ca_name}.pem"
    ca_path.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))

    srv_key, srv_cert = _issue("localhost", ExtendedKeyUsageOID.SERVER_AUTH, san_ip=True)
    srv_cert_path = tmp_path / f"{ca_name}-srv.crt"
    srv_key_path = tmp_path / f"{ca_name}-srv.key"
    srv_cert_path.write_bytes(srv_cert.public_bytes(serialization.Encoding.PEM))
    srv_key_path.write_bytes(
        srv_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )

    cli_key, cli_cert = _issue(client_cn, ExtendedKeyUsageOID.CLIENT_AUTH)
    cli_cert_path = tmp_path / f"{ca_name}-cli.crt"
    cli_key_path = tmp_path / f"{ca_name}-cli.key"
    cli_cert_path.write_bytes(cli_cert.public_bytes(serialization.Encoding.PEM))
    cli_key_path.write_bytes(
        cli_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )

    return {
        "ca": str(ca_path),
        "srv_cert": str(srv_cert_path),
        "srv_key": str(srv_key_path),
        "cli_cert": str(cli_cert_path),
        "cli_key": str(cli_key_path),
    }


def _start_sidecar(auth: AuthConfig | None = None, tls: TlsConfig | None = None):
    secret = os.urandom(32)
    doc_v1, pub = _make_bundle(POLICY_V1, version=1, secret=secret)
    doc_v2, _ = _make_bundle(POLICY_V2, version=2, secret=secret)
    mgr = PolicyManager(ReferencePDP, {"k1": pub})
    mgr.load_bundle(doc_v1)
    car = Sidecar(mgr, auth=auth)
    server = make_server(car, host="127.0.0.1", port=0, tls=tls)
    run_in_thread(server)
    return server, car, doc_v2


def _req(port: int, method: str, path: str, body: dict | None = None, headers: dict | None = None, ctx: ssl.SSLContext | None = None):
    conn_cls = http.client.HTTPSConnection if ctx is not None else http.client.HTTPConnection
    kwargs = {"context": ctx} if ctx is not None else {}
    conn = conn_cls("127.0.0.1", port, timeout=5, **kwargs)
    hdrs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    try:
        conn.request(method, path, body=data, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        return resp.status, raw, dict(resp.getheaders())
    finally:
        conn.close()


def test_reload_rejects_unauth_forged_expired_and_wrong_scope():
    reload_secret = "super-secret-reload-token-value-123"
    read_secret = "super-secret-read-token-value-456"
    expired_secret = "super-secret-expired-token-value-789"
    auth = AuthConfig(
        tokens=(
            TokenEntry.from_plaintext(reload_secret, token_id="reloader", scopes=(SCOPE_RELOAD,)),
            TokenEntry.from_plaintext(read_secret, token_id="reader", scopes=(SCOPE_ADMIN_READ, SCOPE_METRICS_READ)),
            TokenEntry.from_plaintext(expired_secret, token_id="expired", scopes=(SCOPE_RELOAD,), expires_at=1.0),
        )
    )
    server, car, doc_v2 = _start_sidecar(auth=auth)
    try:
        port = server.server_address[1]
        # 1. Unauthenticated /v1/policy/reload -> 401
        st, body, hdrs = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2})
        assert st == 401
        assert "WWW-Authenticate" in hdrs
        assert car.manager.current.policy_version == 1

        # 2. Bypass attempts via trailing slash and query string -> 401
        for bypass_path in ("/v1/policy/reload/", "/v1/policy/reload?admin=1"):
            st, _, _ = _req(port, "POST", bypass_path, {"bundle": doc_v2})
            assert st == 401
            assert car.manager.current.policy_version == 1

        # 3. Forged / invalid token -> 401 and secret never echoed
        forged = "forged-token-do-not-leak-xyz"
        st, body, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {forged}"})
        assert st == 401
        assert forged not in body

        # 4. Malformed auth header -> 401
        st, _, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": "Basic abc"})
        assert st == 401

        # 5. Expired token -> 401 and secret never echoed
        st, body, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {expired_secret}"})
        assert st == 401
        assert expired_secret not in body

        # 6. Wrong scope -> 403
        st, body, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {read_secret}"})
        assert st == 403
        assert read_secret not in body
        assert car.manager.current.policy_version == 1

        # 7. Admin read & metrics work with reader token, rejected without auth
        assert _req(port, "GET", "/v1/policy")[0] == 401
        assert _req(port, "GET", "/metrics")[0] == 401
        assert _req(port, "GET", "/v1/policy", headers={"Authorization": f"Bearer {read_secret}"})[0] == 200
        st, metrics_body, _ = _req(port, "GET", "/metrics", headers={"Authorization": f"Bearer {read_secret}"})
        assert st == 200
        assert reload_secret not in metrics_body
        assert read_secret not in metrics_body

        # 8. /healthz remains unauthenticated for probes
        assert _req(port, "GET", "/healthz")[0] == 200

        # 9. Valid reload token succeeds
        st, body, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {reload_secret}"})
        assert st == 200
        assert reload_secret not in body
        assert car.manager.current.policy_version == 2
    finally:
        server.shutdown()
        server.server_close()


def test_check_auth_policy_is_enforced_when_configured():
    check_tok = "check-only-secret-token"
    admin_tok = "admin-only-secret-token"
    auth = AuthConfig(
        tokens=(
            TokenEntry.from_plaintext(check_tok, token_id="caller", scopes=(SCOPE_CHECK,)),
            TokenEntry.from_plaintext(admin_tok, token_id="admin", scopes=(SCOPE_RELOAD,)),
        ),
        require_auth_for_check=True,
    )
    server, _, _ = _start_sidecar(auth=auth)
    try:
        port = server.server_address[1]
        payload = {"actor": "a", "action": "run_tool", "resource": "read_file", "args": {"input": {"path": "/work/x"}}}
        assert _req(port, "POST", "/v1/check", payload)[0] == 401
        assert _req(port, "POST", "/v1/check", payload, {"Authorization": f"Bearer {admin_tok}"})[0] == 403
        st, body, _ = _req(port, "POST", "/v1/check", payload, {"Authorization": f"Bearer {check_tok}"})
        assert st == 200
        assert json.loads(body)["decision"] == "ALLOW"
    finally:
        server.shutdown()
        server.server_close()


def test_token_rotation_without_downtime(tmp_path: Path):
    tok_file = tmp_path / "tokens.json"
    tok_v1 = "rotation-token-v1"
    tok_v2 = "rotation-token-v2"
    tok_file.write_text(json.dumps([{"id": "k1", "token": tok_v1, "scopes": [SCOPE_RELOAD]}]), encoding="utf-8")
    auth = AuthConfig(token_file=str(tok_file))
    server, _, doc_v2 = _start_sidecar(auth=auth)
    try:
        port = server.server_address[1]
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {tok_v1}"})[0] == 200
        # Dual-active overlap window
        tok_file.write_text(
            json.dumps([
                {"id": "k1", "token": tok_v1, "scopes": [SCOPE_RELOAD]},
                {"id": "k2", "token": tok_v2, "scopes": [SCOPE_RELOAD]},
            ]),
            encoding="utf-8",
        )
        assert auth.reload_tokens() == 2
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {tok_v1}"})[0] == 200
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {tok_v2}"})[0] == 200
        # Complete rotation: revoke v1
        tok_file.write_text(json.dumps([{"id": "k2", "token": tok_v2, "scopes": [SCOPE_RELOAD]}]), encoding="utf-8")
        assert auth.reload_tokens() == 1
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {tok_v1}"})[0] == 401
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, {"Authorization": f"Bearer {tok_v2}"})[0] == 200
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("tls_version", ["1.2", "1.3"])
def test_tls_versions_and_plain_http_rejected(tmp_path: Path, tls_version: str):
    certs = _make_ca_and_certs(tmp_path, ca_name=f"tls-{tls_version}")
    tls = TlsConfig(cert_file=certs["srv_cert"], key_file=certs["srv_key"], min_version=tls_version)
    auth = AuthConfig(tokens=(TokenEntry.from_plaintext("tls-tok", token_id="t", scopes=(SCOPE_RELOAD,)),))
    server, _, _ = _start_sidecar(auth=auth, tls=tls)
    try:
        port = server.server_address[1]
        client_ctx = ssl.create_default_context(cafile=certs["ca"])
        if tls_version == "1.3":
            client_ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        else:
            client_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            client_ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        st, body, _ = _req(port, "GET", "/healthz", ctx=client_ctx)
        assert st == 200
        assert json.loads(body)["ok"] is True

        # Plain HTTP against TLS port must fail
        with pytest.raises((http.client.BadStatusLine, ConnectionError, OSError)):
            _req(port, "GET", "/healthz", ctx=None)
    finally:
        server.shutdown()
        server.server_close()


def test_mtls_accepts_trusted_and_rejects_untrusted_client_cert(tmp_path: Path):
    good = _make_ca_and_certs(tmp_path, ca_name="good-ca", client_cn="allowed-admin")
    evil = _make_ca_and_certs(tmp_path, ca_name="evil-ca", client_cn="allowed-admin")
    tls = TlsConfig(cert_file=good["srv_cert"], key_file=good["srv_key"], client_ca_file=good["ca"], min_version="1.2")
    auth = AuthConfig(mtls_enabled=True, allowed_client_cns=frozenset({"allowed-admin"}))
    server, _, doc_v2 = _start_sidecar(auth=auth, tls=tls)
    try:
        port = server.server_address[1]
        # Trusted client cert succeeds on /v1/policy/reload
        ok_ctx = ssl.create_default_context(cafile=good["ca"])
        ok_ctx.load_cert_chain(good["cli_cert"], good["cli_key"])
        st, _, _ = _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, ctx=ok_ctx)
        assert st == 200

        # No client cert rejected at TLS handshake
        no_cert_ctx = ssl.create_default_context(cafile=good["ca"])
        with pytest.raises((ssl.SSLError, ConnectionError, OSError)):
            _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, ctx=no_cert_ctx)

        # Untrusted CA client cert rejected at TLS handshake
        evil_ctx = ssl.create_default_context(cafile=good["ca"])
        evil_ctx.load_cert_chain(evil["cli_cert"], evil["cli_key"])
        with pytest.raises((ssl.SSLError, ConnectionError, OSError)):
            _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, ctx=evil_ctx)
    finally:
        server.shutdown()
        server.server_close()


def test_mtls_rejects_disallowed_cn_with_403(tmp_path: Path):
    certs = _make_ca_and_certs(tmp_path, ca_name="cn-ca", client_cn="other-service")
    tls = TlsConfig(cert_file=certs["srv_cert"], key_file=certs["srv_key"], client_ca_file=certs["ca"])
    auth = AuthConfig(mtls_enabled=True, allowed_client_cns=frozenset({"admin-only"}))
    server, _, doc_v2 = _start_sidecar(auth=auth, tls=tls)
    try:
        port = server.server_address[1]
        ctx = ssl.create_default_context(cafile=certs["ca"])
        ctx.load_cert_chain(certs["cli_cert"], certs["cli_key"])
        assert _req(port, "POST", "/v1/policy/reload", {"bundle": doc_v2}, ctx=ctx)[0] == 403
    finally:
        server.shutdown()
        server.server_close()


def test_missing_or_invalid_tls_and_startup_security_fail_closed(tmp_path: Path):
    with pytest.raises(AuthConfigError):
        TlsConfig(cert_file=str(tmp_path / "missing.crt"), key_file=str(tmp_path / "missing.key")).build_ssl_context()

    bad_cert = tmp_path / "bad.crt"
    bad_key = tmp_path / "bad.key"
    bad_cert.write_text("not a cert", encoding="utf-8")
    bad_key.write_text("not a key", encoding="utf-8")
    with pytest.raises(AuthConfigError):
        TlsConfig(cert_file=str(bad_cert), key_file=str(bad_key)).build_ssl_context()

    # Non-loopback without TLS or auth must fail closed
    with pytest.raises(AuthConfigError):
        validate_startup_security("0.0.0.0", tls=None, auth=None, allow_insecure_localhost=True)

    # Loopback without TLS/auth requires explicit allow_insecure_localhost
    with pytest.raises(AuthConfigError):
        validate_startup_security("127.0.0.1", tls=None, auth=None, allow_insecure_localhost=False)

    # Explicit dev flag allowed on loopback only
    validate_startup_security("127.0.0.1", tls=None, auth=None, allow_insecure_localhost=True)

    # CLI exits non-zero when starting on 0.0.0.0 without TLS/auth
    key_dir = tmp_path / "keys"
    subprocess.run(
        [sys.executable, "-m", "yog_platform", "bundle", "keygen", "--out", str(key_dir), "--key-id", "k1"],
        cwd=str(ROOT), check=True, capture_output=True, text=True,
    )
    proc = subprocess.run(
        [sys.executable, "-m", "yog_platform", "serve", "--host", "0.0.0.0", "--pub", f"k1:{key_dir / 'k1.public'}"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=15,
    )
    assert proc.returncode == 2
    assert "TLS" in proc.stderr
