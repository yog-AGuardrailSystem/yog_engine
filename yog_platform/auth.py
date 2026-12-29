"""Authentication and TLS/mTLS configuration for the YOG HTTP sidecar (U2).

Keeps transport security and admin authorization completely separate from the
core C11 engine (``yog/``).  Fail-closed rules:

1. Tokens are hashed with SHA-256 on load; raw secrets are never retained in
   memory, logged, or echoed in error messages.
2. Token comparison uses ``hmac.compare_digest`` (constant-time).
3. If ``auth`` is configured, any admin/reload route requires a valid scoped
   bearer token OR a trusted mTLS client certificate (matching the optional
   CN/SAN allowlist).  Missing/invalid/expired credentials return 401; valid
   credentials lacking the required scope return 403.
4. Starting ``serve`` on a non-loopback address without TLS and admin auth
   raises :class:`AuthConfigError` (fail-closed startup).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import os
import ssl
import threading
import time
from dataclasses import dataclass
from typing import Optional

SCOPE_RELOAD = "admin:reload"
SCOPE_ADMIN_READ = "admin:read"
SCOPE_METRICS_READ = "metrics:read"
SCOPE_CHECK = "check"
SCOPE_ALL = "*"


class AuthConfigError(Exception):
    """Raised when TLS or authentication configuration is missing or invalid."""


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _parse_expiry(raw) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = dt.datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.timestamp()
    raise AuthConfigError("token expires_at must be a timestamp number or ISO-8601 string")


def _extract_peer_identity(peer_cert: Optional[dict]) -> Optional[str]:
    """Extract a displayable identity (first DNS SAN or CN) from a verified TLS peer cert."""
    if not peer_cert:
        return None
    for kind, value in peer_cert.get("subjectAltName", ()):
        if kind in ("DNS", "URI", "email") and value:
            return str(value)
    for rdn in peer_cert.get("subject", ()):
        for key, value in rdn:
            if key == "commonName" and value:
                return str(value)
    return None


def _peer_identities(peer_cert: Optional[dict]) -> frozenset[str]:
    names: set[str] = set()
    if not peer_cert:
        return frozenset()
    for kind, value in peer_cert.get("subjectAltName", ()):
        if kind in ("DNS", "URI", "email") and value:
            names.add(str(value))
    for rdn in peer_cert.get("subject", ()):
        for key, value in rdn:
            if key == "commonName" and value:
                names.add(str(value))
    return frozenset(names)


@dataclass(frozen=True)
class TokenEntry:
    """Hashed representation of a single scoped API token."""

    token_id: str
    token_sha256: str
    scopes: frozenset[str]
    expires_at: Optional[float] = None

    @classmethod
    def from_plaintext(
        cls,
        plaintext: str,
        *,
        token_id: str = "token",
        scopes: tuple[str, ...] | frozenset[str] = (SCOPE_RELOAD, SCOPE_ADMIN_READ, SCOPE_METRICS_READ),
        expires_at: Optional[float] = None,
    ) -> "TokenEntry":
        if not plaintext or not plaintext.strip():
            raise AuthConfigError(f"token {token_id!r} must not be empty")
        return cls(
            token_id=token_id,
            token_sha256=_sha256_hex(plaintext),
            scopes=frozenset(scopes),
            expires_at=expires_at,
        )

    def allows(self, scope: str) -> bool:
        return SCOPE_ALL in self.scopes or scope in self.scopes


def load_tokens_from_file(path: str) -> tuple[TokenEntry, ...]:
    """Load scoped tokens from a JSON file.

    Supported formats:
    - ``[{"id": "ci", "token": "...", "scopes": ["admin:reload"], "expires_at": "..."}]``
    - ``[{"id": "ci", "sha256": "<hex>", "scopes": ["admin:reload"]}]``
    - ``{"tokens": [ ... ]}``
    """
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError) as exc:
        raise AuthConfigError(f"failed to load token file {path}: {type(exc).__name__}") from exc
    items = raw.get("tokens") if isinstance(raw, dict) else raw
    if not isinstance(items, list) or not items:
        raise AuthConfigError(f"token file {path} must contain a non-empty list of tokens")
    entries: list[TokenEntry] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise AuthConfigError(f"token entry {index} must be a JSON object")
        token_id = str(item.get("id") or f"token-{index}")
        raw_scopes = item.get("scopes")
        if not isinstance(raw_scopes, list) or not raw_scopes or not all(isinstance(s, str) and s for s in raw_scopes):
            raise AuthConfigError(f"token {token_id!r} must define a non-empty scopes list")
        expires_at = _parse_expiry(item.get("expires_at"))
        if "sha256" in item:
            digest = str(item["sha256"]).strip().lower()
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise AuthConfigError(f"token {token_id!r} has an invalid sha256 digest")
            entries.append(TokenEntry(token_id, digest, frozenset(raw_scopes), expires_at))
        elif "token" in item and isinstance(item["token"], str):
            entries.append(
                TokenEntry.from_plaintext(item["token"], token_id=token_id, scopes=frozenset(raw_scopes), expires_at=expires_at)
            )
        else:
            raise AuthConfigError(f"token {token_id!r} must specify either 'token' or 'sha256'")
    return tuple(entries)


class AuthConfig:
    """Thread-safe authorization policy for sidecar routes."""

    def __init__(
        self,
        *,
        tokens: tuple[TokenEntry, ...] = (),
        token_file: Optional[str] = None,
        require_auth_for_check: bool = False,
        mtls_enabled: bool = False,
        allowed_client_cns: Optional[frozenset[str]] = None,
    ):
        self._lock = threading.Lock()
        self._token_file = token_file
        self._static_tokens: tuple[TokenEntry, ...] = tuple(tokens)
        if token_file is not None:
            loaded = load_tokens_from_file(token_file)
            self._tokens: tuple[TokenEntry, ...] = self._static_tokens + loaded
        else:
            self._tokens = self._static_tokens
        self.require_auth_for_check = bool(require_auth_for_check)
        self.mtls_enabled = bool(mtls_enabled)
        self.allowed_client_cns = frozenset(allowed_client_cns) if allowed_client_cns else None

    @property
    def has_credentials_configured(self) -> bool:
        with self._lock:
            return bool(self._tokens) or self.mtls_enabled

    def reload_tokens(self) -> int:
        """Reload tokens from ``token_file`` atomically for zero-downtime rotation."""
        if self._token_file is None:
            raise AuthConfigError("cannot reload tokens: no token_file configured")
        new_tokens = load_tokens_from_file(self._token_file)
        with self._lock:
            self._tokens = self._static_tokens + new_tokens
        return len(self._tokens)

    def authorize(
        self,
        scope: str,
        *,
        auth_header: Optional[str],
        peer_cert: Optional[dict] = None,
        now: Optional[float] = None,
    ) -> tuple[bool, int, str, Optional[str]]:
        """Check whether the request is authorized for ``scope``.

        Returns ``(allowed, http_status, reason, caller_id)``.
        Never includes raw tokens or secret material in ``reason`` or ``caller_id``.
        """
        current_time = time.time() if now is None else now

        # 1. Check bearer token when provided.
        if auth_header is not None:
            scheme, _, credential = auth_header.partition(" ")
            stripped = credential.strip()
            if scheme.lower() != "bearer" or not stripped or " " in stripped:
                return False, 401, "invalid authorization header", None
            candidate_hash = _sha256_hex(stripped)
            matched: Optional[TokenEntry] = None
            with self._lock:
                tokens = self._tokens
            for entry in tokens:
                if hmac.compare_digest(candidate_hash, entry.token_sha256):
                    matched = entry
            if matched is None:
                return False, 401, "invalid credentials", None
            if matched.expires_at is not None and current_time >= matched.expires_at:
                return False, 401, "credentials expired", matched.token_id
            if not matched.allows(scope):
                return False, 403, "insufficient scope", matched.token_id
            return True, 200, "ok", f"token:{matched.token_id}"

        # 2. Check verified mTLS peer certificate when mTLS is enabled.
        if self.mtls_enabled and peer_cert:
            identities = _peer_identities(peer_cert)
            primary = _extract_peer_identity(peer_cert)
            if self.allowed_client_cns is not None and not (identities & self.allowed_client_cns):
                return False, 403, "client certificate identity is not allowed", primary
            return True, 200, "ok", f"mtls:{primary or 'verified'}"

        return False, 401, "authentication required", None


@dataclass(frozen=True)
class TlsConfig:
    """Server TLS/mTLS configuration."""

    cert_file: str
    key_file: str
    client_ca_file: Optional[str] = None
    min_version: str = "1.2"

    def build_ssl_context(self) -> ssl.SSLContext:
        if not self.cert_file or not os.path.isfile(self.cert_file):
            raise AuthConfigError(f"TLS certificate file not found: {self.cert_file}")
        if not self.key_file or not os.path.isfile(self.key_file):
            raise AuthConfigError(f"TLS private key file not found: {self.key_file}")
        if self.min_version == "1.2":
            minimum = ssl.TLSVersion.TLSv1_2
        elif self.min_version == "1.3":
            minimum = ssl.TLSVersion.TLSv1_3
        else:
            raise AuthConfigError(f"unsupported TLS minimum version: {self.min_version!r} (use '1.2' or '1.3')")
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = minimum
            ctx.load_cert_chain(certfile=self.cert_file, keyfile=self.key_file)
            if self.client_ca_file is not None:
                if not os.path.isfile(self.client_ca_file):
                    raise AuthConfigError(f"TLS client CA file not found: {self.client_ca_file}")
                ctx.verify_mode = ssl.CERT_REQUIRED
                ctx.load_verify_locations(cafile=self.client_ca_file)
        except AuthConfigError:
            raise
        except (ssl.SSLError, OSError) as exc:
            raise AuthConfigError(f"invalid TLS configuration: {type(exc).__name__}") from exc
        return ctx


def is_loopback_host(host: str) -> bool:
    """Return True only for loopback bind addresses (127.0.0.1, ::1, localhost)."""
    text = host.strip().lower()
    if text == "localhost":
        return True
    try:
        return ipaddress.ip_address(text).is_loopback
    except ValueError:
        return False


def validate_startup_security(
    host: str,
    *,
    tls: Optional[TlsConfig],
    auth: Optional[AuthConfig],
    allow_insecure_localhost: bool = False,
) -> None:
    """Fail closed if the sidecar is started without required TLS/auth protection."""
    has_auth = auth is not None and auth.has_credentials_configured
    if is_loopback_host(host):
        if not (tls and has_auth) and not allow_insecure_localhost:
            raise AuthConfigError(
                "refusing to start without TLS and admin auth; pass --tls-cert/--tls-key with "
                "--admin-token-file/--admin-token-env/--tls-client-ca, or pass --allow-insecure-localhost for local dev"
            )
        return
    if tls is None:
        raise AuthConfigError(
            f"refusing to bind non-loopback host {host!r} without TLS (--tls-cert and --tls-key)"
        )
    if not has_auth:
        raise AuthConfigError(
            f"refusing to bind non-loopback host {host!r} without admin authentication "
            "(--admin-token-file, --admin-token-env, or --tls-client-ca)"
        )
