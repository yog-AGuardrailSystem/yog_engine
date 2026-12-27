# P0-9: WASM CI Blocking Recommendation (Owner Action Required)

Status: **RECOMMENDATION ONLY — `.github/` is a protected path and was NOT edited.**
Branch: `feat/p0-7-evidence-index` (base `a13dc28`).

## Recommendation

**Make the `wasm` CI job blocking** to support long-term WebAssembly stability
across releases.

Rationale:
- `.github/workflows/release.yml` (`build-wasm-and-rust`, lines 90–123) already
  builds and uploads `yog-wasm.tar.gz` as a release artifact.
- `.github/workflows/security.yml` (lines 89–90) already audits `bindings/wasm`.
- `docs/VERIFICATION_LOG.md` records that the `wasm` job passed on `main@1e06b15`
  using the pinned `emscripten/emsdk:3.1.64` container.
- Keeping `continue-on-error: true` allows regressions in `yog/src/api/wasm.c`
  or `bindings/wasm` to merge silently on every PR while release builds and
  security audits still treat WASM as a shipped target.
- Making it blocking aligns CI with `docs/UPGRADE_ASSESSMENT.md` section 5
  (P0-D item 3: "Make WASM blocking") and closes P0-9.

## Current State Found (Read-Only Inspection)

Only one `continue-on-error` occurrence exists across `.github/workflows/*.yml`:

- **File:** `.github/workflows/ci.yml`
- **Lines 258–264:**
  ```yaml
    wasm:
      name: WebAssembly build (non-blocking)
      runs-on: ubuntu-latest
      continue-on-error: true
      timeout-minutes: 20
      container:
        image: emscripten/emsdk:3.1.64
  ```

## Exact Change for the Owner to Apply

In `.github/workflows/ci.yml`:

1. **Line 259:** change `name: WebAssembly build (non-blocking)` to
   `name: WebAssembly build`.
2. **Line 261:** delete `continue-on-error: true`.
3. Add `WebAssembly build` to the required status checks in branch protection
   (per `docs/agent/OWNER_GUIDE.md`).

```diff
   wasm:
-    name: WebAssembly build (non-blocking)
+    name: WebAssembly build
     runs-on: ubuntu-latest
-    continue-on-error: true
     timeout-minutes: 20
     container:
       image: emscripten/emsdk:3.1.64
```

## Alternative (Only If Owner Declines Long-Term Support)

If the owner decides not to support WASM as a blocking target, instead of
removing `continue-on-error: true`, explicitly mark `bindings/wasm` as
unsupported/experimental in `README.md`, `docs/PLATFORM_SUPPORT.md` and
`docs/EVIDENCE_INDEX.md`, and remove it from `release.yml`'s blocking release
artifacts.
