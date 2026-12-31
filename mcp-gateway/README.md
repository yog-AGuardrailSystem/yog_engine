# yog-mcp-gateway

Start the policy service, then the gateway. Both read the same token.

```sh
export YOG_AUTHZ_TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
python -m yog_platform authz --bundle policy.yogb --pub main:main.public \
  --yogc yog/build-release/yogc --audit authz-audit.log --env stage=dev
yog-mcp-gateway --config gateway.json                       # stdio
yog-mcp-gateway --config gateway.json --transport http --listen 127.0.0.1:8800
```

`gateway.json`:

```json
{
  "authz": {"url": "http://127.0.0.1:8788", "token_env": "YOG_AUTHZ_TOKEN"},
  "stdio_identity": {"actor_id": "local-dev", "scopes": []},
  "http_identities": [{"actor_id": "ci-agent", "token_sha256": "<sha256 hex of its token>", "tenant_id": "acme"}],
  "upstreams": [
    {"name": "fs", "command": ["my-fs-server"]},
    {"name": "api", "url": "https://mcp.example.com/mcp", "headers": {"Authorization": "Bearer env:API_TOKEN"}}
  ]
}
```

Policies name tools `server__tool`. Declare `input has_scope(text, text)` to use scopes.

## Security rules

- The gateway does transport, identity, credentials and aggregation; policy decisions and obligations stay in
  the Python `Gateway`, behind the loopback-only, bearer-token-authenticated authorization service. Any failure
  of that service is a denial.
- Only tools are proxied. Resources, prompts, sampling and elicitation are not supported, and an upstream
  request for input is blocked.
- Tool names are `server__tool`; server names cannot contain `_`. The tool list is fixed at startup, output
  schemas are removed, listings are filtered per actor, and the list is empty if the authorization service is
  unreachable.
- Identity comes from the host config (`stdio_identity`) for stdio and from hashed static bearer tokens for
  HTTP until U7 (OIDC). Agent-supplied fields are ignored. A tenant becomes the scope `tenant:<id>`.
- Credentials are `env:NAME` or `file:PATH` references only. Literal secrets in the config are refused, child
  environments are not inherited, no inbound token is forwarded to upstreams, and secrets are never logged.
- Arguments must be a JSON object with no duplicate keys, at most 256 KiB and depth at most 32. The same bytes
  are evaluated and forwarded.
- When `max_output_bytes` applies, only one joined text item is returned and non-text output is withheld.
- Limits: 64 calls in flight, 256 connections, 128 sessions, 1 MiB request bodies, 8 s authorization timeout
  and 60 s upstream timeout.
- TLS is required for any non-loopback listen address.
- Redaction matches a secret literally, JSON-escaped or base64. An upstream that splits or otherwise encodes a
  secret can get it through.
- Out of scope: OIDC (U7), secret manager/OAuth (U8), an approval surface (U9; approval ids are returned but
  nothing outside the process can issue a token), policy reload in `authz` (restart it), history and
  information-flow facts, and shadow mode.
- Not production ready until U7, U8 and an external review.
