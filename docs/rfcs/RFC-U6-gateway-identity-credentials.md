# RFC-U6: MCP Gateway Runtime, Identity Mapping, and Credential Brokering

- **Status:** Draft
- **Backlog ID:** U6 (Priority: P0; foundation for U7, U8)
- **Scope:** Gateway runtime (`stdio` + Streamable HTTP MCP), multi-server aggregation, sessions

## 1. Context & Problem

AI agents connect to multiple MCP tool servers over `stdio` and Streamable HTTP. Today, YOG lacks a unified gateway runtime that:
1. Aggregates multiple upstream MCP servers behind a single policy-enforced boundary.
2. Establishes verified actor/session identity from host/transport data (Invariant 3).
3. Prevents agents from ever seeing downstream credentials (Invariant 4).

> **Owner Decision Required:** Implementation language for the standalone gateway binary (Go vs. Rust) is an owner decision per `docs/agent/BACKLOG.md`.

## 2. Goals & Non-Goals

- **Goals:**
  - Support `stdio` and Streamable HTTP MCP transports with session management and multi-server tool aggregation.
  - Enforce YOG policy on every `tools/call` (and tool discovery filtering) via the concurrent engine (U5).
  - Define the clean boundary for inbound identity (U7) and downstream credential brokering (U8).
- **Non-Goals:**
  - Implementing full OIDC/JWT IdP integration (U7) or secret-manager OAuth exchange (U8) in this RFC—only their gateway interfaces.

## 3. Proposed Design

1. **Transport & Aggregation:**
   - **Inbound:** Accept MCP `stdio` (local agent) and Streamable HTTP (remote/networked agent) sessions.
   - **Outbound:** Maintain managed connections to configured upstream MCP servers (`stdio` subprocesses or HTTP endpoints) with namespace prefixing to avoid tool-name collisions.
   - **Policy Hook:** Every `tools/call` is intercepted, normalized into a YOG evaluation request, and evaluated before forwarding. Any engine error, timeout, or `DENY` blocks the call.
2. **Verified Identity Boundary (Invariant 3):**
   - Session identity (`actor_id`, `tenant_id`, `scopes`) is derived strictly from verified transport/host metadata (e.g., OS user/process for `stdio`, mTLS/OIDC token claims for HTTP in U7).
   - Agent-supplied fields (e.g., `arguments.user`, `meta.actor`) are **never** trusted as identity.
3. **Credential Isolation Boundary (Invariant 4):**
   - Downstream MCP credentials (API keys, OAuth tokens) live only in the gateway/credential-broker layer.
   - The gateway strips/blocks any credential-like fields from agent-visible tool responses and error messages.

## 4. Threat Model

| Threat | Vector | Mitigation |
| --- | --- | --- |
| Identity spoofing | Agent passes `actor: "admin"` in tool args | Ignore agent-supplied identity; bind `actor_id` from verified session |
| Credential leakage | Upstream error or tool output echoes token | Gateway credential broker injects auth outbound only; redact/strip secrets in responses/logs |
| Tool-name shadowing | Malicious upstream registers same tool name | Explicit server namespace prefixing (`server__tool`) |
| Policy bypass | Direct call or malformed JSON-RPC | Strict JSON-RPC schema validation; fail-closed on parse/engine error |

## 5. Testable Acceptance Criteria

1. **Official MCP SDK e2e:** Official MCP SDK client (`stdio` and Streamable HTTP) connects, lists aggregated tools from >=2 upstream servers, and executes allowed `tools/call` requests.
2. **Policy enforcement:** Denied `tools/call` requests are blocked at the gateway and never reach the upstream MCP server.
3. **Identity spoofing negative test:** Agent-supplied identity fields in tool arguments do not alter the evaluated `actor_id`.
4. **No-leak check:** Downstream credentials configured for upstream MCP servers never appear in agent-visible responses or gateway logs.
5. **Fail-closed:** Stopping or timing out the policy engine causes all `tools/call` requests to fail closed (`DENY`).

## 6. Proposed decisions

- Gateway runtime in Go (`mcp-gateway/`), using github.com/modelcontextprotocol/go-sdk v1.9.1.
- Policy decisions and obligations stay in Python `yog_platform.gateway.Gateway`, served to the Go
  process by a loopback-only, token-authenticated service (`python -m yog_platform authz`).
- Tools are exposed as `server__tool`. Only tools are proxied.
- Identity: host config for stdio; hashed static bearer tokens for HTTP until U7.
- Credentials: env/file references only; never inherited, forwarded from the client, or logged.
- Depends on U5 and its follow-up fix.
