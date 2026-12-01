# Changelog

All notable changes to YOG are documented in this file.

## [0.2.0a1] - Unreleased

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
