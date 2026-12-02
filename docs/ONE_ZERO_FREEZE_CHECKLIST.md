# YOG 1.0 Release Freeze Checklist

This checklist gates tagging `v1.0.0` and publishing packages to PyPI, crates.io, and npm.

## 1. Technical & CI Gates (Repository)

- [x] **Linux benchmark evidence & claims reconciliation** (PR #27, `feat/linux-benchmark-evidence`)
- [x] **Pilot integration gates** — HTTP, MCP, LangChain, OpenAI Agents, Claude SDK hook, container & Kubernetes checks (PR #28, `feat/pilot-readiness-integrations`)
- [x] **Robustness campaigns** — `fuzz_compile`/`fuzz_builtin` libFuzzer targets, 95-test red-team suite, multi-threaded soak harness (PR #29, `feat/fuzz-redteam-soak`)
- [x] **Release packaging & observability** — self-contained wheel bundling, `.github/workflows/release.yml` with `SHA256SUMS.txt` and Cosign signing, OTLP/HTTP traces, user docs & `CHANGELOG.md` (`feat/release-packaging`)
- [x] **External review package, beta kit & SemVer/deprecation policy** (`feat/one-zero-freeze`)
- [ ] **All stacked PRs merged to `main`** and `ci.yml` green on `main` across Linux, Windows, and macOS.

## 2. ABI & Interface Freeze

- [ ] `yog/include/api/yog.h` (`YOG_VERSION_STRING` = `"1.0.0"`) frozen with no unreviewed struct/signature changes.
- [ ] `bindings/python/pyproject.toml`, `bindings/rust/Cargo.toml`, and `bindings/wasm/package.json` versions bumped to `1.0.0`.
- [ ] `CHANGELOG.md` updated with `1.0.0` release date and summary.

## 3. External Gates (Non-Repository)

- [ ] **Independent security review** completed and signed off in [EXTERNAL_REVIEW_PACKAGE.md](EXTERNAL_REVIEW_PACKAGE.md) with zero open Critical/High findings.
- [ ] **External beta programme** exit criteria met ([BETA_PROGRAMME.md](BETA_PROGRAMME.md)).

## 4. Tag & Publish

- [ ] Create signed tag `v1.0.0` on `main` and push to trigger `.github/workflows/release.yml`.
- [ ] Verify GitHub Release contains multi-OS archives, wheels, `yog-wasm.tar.gz`, `SHA256SUMS.txt`, and Cosign `.sig`/`.pem`.
- [ ] Publish `yog-policy` to PyPI, `yog` to crates.io, and `yog-engine-wasm` to npm.
