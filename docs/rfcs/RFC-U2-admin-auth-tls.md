# RFC-U2: Admin/Reload Authentication and TLS/mTLS Transport

- **Status:** Draft
- **Backlog ID:** U2 (Priority: P0)
- **Scope:** `yog_platform/` sidecar/admin endpoints and deployment transport

## 1. Context & Problem

The `yog_platform` HTTP sidecar exposes administrative and policy-reload endpoints (e.g., `/v1/policy/reload`) alongside evaluation endpoints. Without mandatory authentication and transport encryption:
- Any network-reachable caller can trigger policy reloads, cause denial of service, or tamper with runtime policy state.
- Plaintext HTTP exposes bearer tokens, audit metadata, and decision payloads to passive eavesdropping or active MITM injection.

## 2. Goals & Non-Goals

- **Goals:**
  - Require strong authentication on all admin/reload endpoints by default (fail closed if auth config is missing or invalid).
  - Support TLS 1.3 (minimum TLS 1.2) for server transport and optional/recommended mTLS for service-to-service and admin callers.
  - Provide a documented, reproducible secure deployment path.
- **Non-Goals:**
  - Replacing the core C11 engine (`yog/`) or adding network/auth code to `yog/`.
  - Full OIDC/JWT user delegation (covered by U7).

## 3. Proposed Design

1. **Admin Endpoint Protection:**
   - Separate admin/reload routes from data-plane evaluation routes where possible, or enforce a dedicated admin auth middleware on `/v1/policy/reload` and any `/v1/admin/*` routes.
   - Support two auth modes for admin callers:
     1. **mTLS client certificate** (verified against a configured client CA bundle, with optional SAN/CN allowlist).
     2. **Scoped bearer token** (constant-time comparison against a hashed/loaded secret, never logged).
   - If neither mTLS client CA nor admin token is configured, the sidecar **must fail closed** on startup (or reject all admin requests with `401`/`403`—never allow unauthenticated admin access).
2. **TLS / mTLS Transport:**
   - Configure server TLS with explicit cert/key paths, TLS 1.2+ (preferring TLS 1.3), and strong cipher suites.
   - Support `SIGHUP` or explicit reload for certificate rotation without dropping active evaluations.
   - Localhost-only plaintext binding (`127.0.0.1`) may be permitted only behind an explicit `--allow-insecure-localhost` flag for local development, never as the default for non-loopback binds.
3. **Audit & Logging:**
   - Log all admin/reload attempts (timestamp, caller identity/cert subject, outcome `ALLOW`/`DENY`, policy hash) without logging raw tokens or keys.

## 4. Threat Model

| Threat | Vector | Mitigation |
| --- | --- | --- |
| Unauthenticated policy reload | Attacker hits `/v1/policy/reload` | Mandatory admin auth middleware; fail-closed if unconfigured |
| Forged / replayed admin token | Weak comparison or leaked token | Constant-time token compare; TLS required; never log tokens |
| MITM / eavesdropping | Plaintext HTTP on non-loopback | TLS 1.2+ mandatory for non-loopback; mTLS for high-trust admin |
| Rogue client cert | Any cert signed by public CA | Pin dedicated internal client CA + SAN/CN allowlist |

## 5. Testable Acceptance Criteria

1. **Unauthenticated rejection:** `POST /v1/policy/reload` without credentials returns `401 Unauthorized` (or `403 Forbidden`).
2. **Forged/invalid token rejection:** `POST /v1/policy/reload` with an invalid or malformed bearer token returns `401`/`403` and does not reload policy.
3. **mTLS enforcement:** When mTLS is enabled, connections without a valid client certificate signed by the configured CA are rejected at the TLS handshake.
4. **Fail-closed startup:** Starting the sidecar on a non-loopback address without TLS/admin auth configuration fails with a non-zero exit code and clear error message.
5. **No secret leakage:** Automated log inspection during auth failure and success tests confirms no bearer tokens or private keys appear in logs.
