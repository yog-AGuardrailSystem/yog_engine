# RFC-U5: Concurrent Engine Evaluation, Worker Pool, and Backpressure

- **Status:** Draft
- **Backlog ID:** U5 (Priority: P0)
- **Scope:** `yog_platform/` (`engine.py` / runtime) and C11 engine thread-safety boundary

## 1. Context & Problem

Currently, `yog_platform/engine.py` serializes policy evaluations behind a single global lock. Under concurrent agent tool-call load, throughput cannot scale across CPU cores, and slow or bursty requests can queue unboundedly, risking timeouts or memory exhaustion.

## 2. Goals & Non-Goals

- **Goals:**
  - Scale evaluation throughput across CPU cores without data races.
  - Enforce bounded queues, per-request timeouts, and explicit backpressure.
  - Preserve **Invariant 1 (Fail closed)** and **Invariant 2 (Determinism)**: overload, timeout, or worker failure must never yield `ALLOW`.
- **Non-Goals:**
  - Adding threading primitives or network/queueing code inside the core C11 engine (`yog/`).

## 3. Proposed Design

1. **Stateless / Isolated Evaluation Contexts:**
   - Keep the compiled policy immutable once loaded.
   - Run evaluations across a bounded worker pool (thread pool releasing the GIL in C/ctypes/cffi, or process/worker pool) where each worker uses its own isolated evaluation scratch/context.
   - Policy reload swaps the active immutable policy reference atomically (e.g., RCU-style reference swap) so in-flight evaluations finish against their snapshot without blocking new readers.
2. **Bounded Queue & Backpressure:**
   - Configure `max_workers` and `max_queue_depth`.
   - When the queue is full, immediately reject new requests with `DENY` (or HTTP `429`/`503` mapped to fail-closed `DENY` at the caller).
3. **Timeouts:**
   - Enforce a strict per-evaluation deadline (`eval_timeout_ms`).
   - On timeout, return `DENY` with reason `EVAL_TIMEOUT` and emit an audit record.

## 4. Threat Model

| Threat | Vector | Mitigation |
| --- | --- | --- |
| Data race / UAF on reload | Concurrent eval during policy reload | Immutable policy snapshots; atomic pointer/ref swap; refcounting |
| Overload / DoS | Flood of complex tool-call requests | Bounded queue + immediate fail-closed `DENY` on saturation |
| Fail-open on timeout | Slow evaluation returns default/None | Explicit `DENY` on timeout or worker exception |
| Cross-request state leak | Shared mutable scratch buffer | Per-worker/per-request isolated evaluation state |

## 5. Testable Acceptance Criteria

1. **Multi-core scaling:** Benchmark curve shows evaluation throughput increases with worker count up to available cores on a multi-core host.
2. **ThreadSanitizer (TSan) clean:** Concurrent evaluation + policy reload stress test passes under TSan with zero data races.
3. **Overload fail-closed:** Saturating `max_queue_depth` returns `DENY` (never `ALLOW` or `500` interpreted as allow) for excess requests.
4. **Timeout fail-closed:** Injecting a slow/stalled evaluation exceeding `eval_timeout_ms` returns `DENY` within bounded latency.
5. **Determinism:** Same policy + same input produces identical decisions under 1-worker and N-worker concurrent runs.
