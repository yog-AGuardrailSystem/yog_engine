# End-to-End (L7) Tests

This directory holds the P0-10 end-to-end test skeleton.

## Run

```bash
python -m pytest tests/e2e/ -v
```

What `test_e2e_sidecar.py` does:

1. Generates an Ed25519 keypair and builds a signed v2 policy bundle via
   `python -m yog_platform bundle keygen` and `bundle build`.
2. Starts a real `python -m yog_platform serve` subprocess on a free localhost
   port and waits for `GET /healthz` to return `200`.
3. Sends real v2 `POST /v1/check` requests and verifies `ALLOW`, `DENY`, and
   `REQUIRE_APPROVAL` decisions.
4. Verifies the written `audit.jsonl` hash chain (`yog_platform.audit.verify`)
   and confirms all three decisions are recorded in order.
5. Shuts down the sidecar subprocess cleanly.

## `yogc` Requirement

These tests **never** fall back to a fake/mock engine. They locate a real
built `yogc` via `tests/integration/_support.py:require_yogc()` (set `YOGC` or
build `yog/build*/yogc[.exe]`). On a machine with no built `yogc`, pytest skips
with an explicit message; `tools/gates/verify.py` fails on unexpected skips.
(P0-2 adds `CI` / `YOG_REQUIRE_ENGINE` hard-failure enforcement on a separate
branch.)
