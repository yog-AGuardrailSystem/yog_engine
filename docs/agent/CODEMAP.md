# Code map (update in the same PR that changes it)

## Decision path
`.yog` text -> lexer -> parser -> sema -> IR -> VM (C) <- `api/` (C ABI, JSON request)
-> `yogc` / shared library -> `yog_platform/engine.py` -> `gateway.py` <- sidecar, MCP proxy, adapters.

| Path | One job |
| --- | --- |
| `yog/src/lexer`, `parser` | text to tokens, tokens to AST |
| `yog/src/sema` | symbol table and semantic checks |
| `yog/src/ir` | IR build and dump |
| `yog/src/vm` | unification and rule evaluation (`engine.c` is the largest, riskiest file) |
| `yog/src/builtin` | built-in predicates |
| `yog/src/api` | public C API, JSON parsing, typed requests, WASM entry |
| `yog/include/api/yog.h` | frozen public ABI and version string |
| `yog/tools` | `yogc` CLI, lexer dump |
| `reference/yog_ref.py` | reference interpreter used as the oracle |
| `bindings/{python,rust,wasm}` | thin wrappers over the ABI |
| `yog_platform/engine.py`, `pdp.py` | engine backends, `PooledEngine` bounded worker pool/timeouts/backpressure, decision interface |
| `yog_platform/gateway.py` | enforcement point; `adapters/` frameworks; `mcp_proxy.py` stdio MCP |
| `yog_platform/sidecar.py` | HTTP service |
| `yog_platform/authz_server.py` | loopback authorization service for `mcp-gateway/` |
| `mcp-gateway/` | Go MCP gateway: transport, identity, credentials, aggregation |
| `bundle.py`, `ed25519.py`, `policy.py`, `imports.py` | signed bundles, loading, reload, rollback |
| `approvals.py`, `audit.py`, `delegation.py`, `cache.py` | approvals, hash-chain log, delegation, cache |
| `extractors/`, `url_reputation.py`, `provenance.py`, `info_flow.py`, `history.py` | trusted facts |
| `schema.py`, `analysis*.py`, `compare.py`, `smt.py`, `partial_eval.py` | schema and analysis |
| `cli.py`, `repl.py`, `lsp.py`, `format.py`, `testing.py`, `trace.py`, `cedar_import.py` | tooling |
| `telemetry.py`, `decision_log.py` | metrics and decision logs |
| `claude_hook.py` | Claude Code PreToolUse enforcement |
| `deploy/` | Dockerfile, Kubernetes |
| `tests/platform`, `tests/security`, `tests/soak`, `tests/integration`, `tests/golden`, `yog/tests` | see TESTING.md |
| `yog/tests/api/test_thread_safety.c` | shared-handle concurrent evaluation and reload stress test (run under TSan) |
| `benchmarks/engine_pool_scaling.py` | worker-pool throughput, tail latency and determinism evidence |

## Where to start on a bug
| Symptom | Look at |
| --- | --- |
| Wrong decision | reproduce with `yogc`; compare with `reference/yog_ref.py`; then sema, ir, vm |
| Policy rejected or accepted wrongly | lexer, parser, sema, `docs/SPEC.md` |
| Request or JSON error | `api/json.c`, `api/request.c` |
| Right in `yogc`, wrong via platform | `engine.py`, `gateway.py`, the relevant extractor |
| HTTP, reload, MCP | `sidecar.py`, `policy.py`, `bundle.py`, `mcp_proxy.py` |
| Approval or audit | `approvals.py`, `audit.py` |

Bug fixing order: reproduce as a failing test, find the first wrong value along the decision path, fix the
cause (not the symptom), search for the same mistake elsewhere, record root cause in the issue.

Code graph tools (e.g. Graphify) are optional. At this size, `rg` plus this map is enough; if one is
adopted, it needs owner approval and its output is a hint, never evidence.
