# Changelog

All notable changes to YOG are documented in this file.

## [Unreleased]

### Added
- **U6 MCP gateway**: Go gateway (`mcp-gateway/`) for stdio and Streamable HTTP MCP, with multi-server tool
  aggregation, `server__tool` names, identity from host config or hashed static bearer tokens, env/file
  credentials, argument validation, secret redaction and bounded resources.
- **Authorization service**: loopback-only, bearer-token-authenticated `python -m yog_platform authz` exposing
  `Gateway` decisions, post-call obligations and per-actor tool-list filtering to the MCP gateway.

### Fixed
- **U5 follow-up**: overload no longer retires healthy engine backends or runs stale queued requests; the
  sidecar caps live connections, and engine-failure audit records carry `reason_code`.

## [1.0.0] - 2026-12-07

First stable release. Freezes the C ABI declared in `yog.h` and moves the C library, Python wheel, Rust crate, WASM package and VS Code extension to a single version, 1.0.0. It includes everything from the 0.2.0a1 pre-release below.

### Added
- **Packaging & Release CI**: release workflow with multi-OS builds, `SHA256SUMS.txt` and Sigstore Cosign signing; self-contained `yog-policy` Python wheel; CMake install rules for `yog_shared`.
- **OpenTelemetry Traces**: `OtlpTraceExporter` wired into `Sidecar` and `yog_platform serve`.
- **User Documentation**: tutorial, cookbook, migration guide and API reference.
- **Robustness Campaigns**: libFuzzer targets, nightly soak harness and a blocking `robustness` CI job.
- **Pilot Integrations**: HTTP gateway, MCP SDK, LangChain, OpenAI Agents and Claude Agent SDK hook contracts, container sidecar smoke test, Kubernetes manifest validation.
- **Linux Benchmarks & Agent Security**: committed benchmark suite, URL reputation with lookalike detection, fail-closed provenance, bounded cross-step information flow.

### Breaking changes
- The C ABI and result struct changed in 0.2.0: `YogDecision` has a new value and the result now carries obligations. Rebuild against the new `yog.h`, and make sure any code that switches on `YogDecision` handles the new value.
- The text context string of `yog_check()` remains for trusted callers only. Untrusted values must use the JSON path.
- Policies without a `version` statement, and policies that use no v2 construct, behave as before.

### Upgrade notes
- C: rebuild against the new `yog.h`; `YOG_VERSION_STRING` is now `"1.0.0"`.
- Python: `yog.__version__` is now `"1.0.0"`.
- Rust and WASM: bump the crate and package dependencies to 1.0.0.
- See `docs/MIGRATION.md` for step-by-step migration instructions.

## [0.2.0a1] - Pre-release, superseded by 1.0.0

### Added
- **Packaging & Release CI**: Self-contained `yog-policy` Python wheel bundling `libyog`/`yog.dll`, CMake install rules for `yog_shared`, and `.github/workflows/release.yml` with multi-OS builds, `SHA256SUMS.txt`, and Sigstore Cosign signing.
- **OpenTelemetry Traces**: `OtlpTraceExporter` (`/v1/traces`) in `yog_platform/telemetry.py` wired into `Sidecar` and `yog_platform serve`.
- **User Documentation**: `docs/TUTORIAL.md`, `docs/COOKBOOK.md`, `docs/MIGRATION.md`, and `docs/API_REFERENCE.md`.
- **Robustness Campaigns**: `fuzz_compile` and `fuzz_builtin` libFuzzer targets, blocking `robustness` CI job, nightly `robustness.yml`, 95-test red-team suite, and multi-threaded soak harness.
- **Pilot Integrations**: Real HTTP gateway, official MCP SDK, LangChain, OpenAI Agents, Claude Agent SDK hook contract, hardened container sidecar smoke test, and Kubernetes manifest validation.
- **Linux Benchmarks & Agent Security**: Committed Linux benchmark suite, URL reputation with lookalike detection, fail-closed provenance, and bounded cross-step information flow.

## [0.1.0] - Alpha

### Added
- C11 lexer, parser, semantic analyzer, clause-table IR, unification VM, and `yogc` CLI.
- Python reference implementation (`reference/yog_ref.py`), differential test suite, and initial `yog_platform` sidecar/bundle tooling.
