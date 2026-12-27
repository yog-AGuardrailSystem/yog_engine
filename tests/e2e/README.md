# End-to-End (L7) Tests

Run with:

```bash
python -m pytest tests/e2e/
```

## `yogc` resolution

`tests/e2e/test_e2e_sidecar.py` starts a real `python -m yog_platform serve`
process and exercises `/healthz`, `/v1/check` (`ALLOW`, `DENY`,
`REQUIRE_APPROVAL`), and audit log verification.

- If a built `yogc` binary is available via `YOGC`, on `PATH`, or under
  `yog/build*/yogc[.exe]`, it is used directly.
- Otherwise, the test creates a temporary wrapper around
  `tests/platform/fake_yogc.py` so the full sidecar HTTP, bundle, and audit
  pipeline can still be verified end-to-end.
