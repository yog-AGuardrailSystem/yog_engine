# YOG upgrade assessment: what it takes to reach competitor parity

Date: 2026-12-26
Baseline: commit `8fa72ec` (`feat/final-presentation-thesis`, containing the merged
main work and the 1.0 candidate code). This is an assessment, not an
implementation plan commit; no existing file was changed for it.

> **Status update 2026-12-28:** current `main` is `ca46b43`; the agent kit is
> installed on `chore/agent-kit` at `47079be`. `8fa72ec` is on a divergent
> branch and is not an ancestor of current `main`/`chore/agent-kit`, so this
> assessment is a historical baseline, not a diff against current main. The
> Windows `verify.py quick` gate passed at `47079be` (1,451 passed, 5 allowed
> skips; evidence in `evidence/verify-quick-47079bedc9e31fc61484ffacbfe77751da1e68db.json`);
> Linux/macOS `full` and L7-L9 remain unverified. The live AgentDojo `v1.2.2`
> primary run in local `yog_demo` artifacts (949 pairs/arm, model
> `deepseek-v4.1-flash:free`) produced guarded utility 831/949 vs unguarded
> 869/949 and reviewed ASR 0/949 in both arms; it is not evidence of ASR
> mitigation and does not close U14/#62. See
> `docs/agent/EXECUTION_PLAN.md` and `docs/agent/reports/2026-12-28.md`.

Evidence used: the repository source, specifications, test/CI configuration and
verification documents, plus public competitor documentation through December
2026. Competitor capabilities are described from public material and were not
independently benchmarked for this assessment.

---

## 1. Executive verdict

**YOG is a credible policy decision point (PDP) prototype. It is not yet a
competitive agent-authorization product.**

The core is stronger than most early-stage policy projects:

- deterministic `ALLOW` / `DENY` / `REQUIRE_APPROVAL` decisions with obligations;
- a small, fail-closed C11 engine with typed JSON requests and resource limits;
- signed policy bundles with staged reload, self-tests and rollback;
- a gateway/adapters layer with extractors, taint, delegation, approval tokens
  and a hash-chained audit log;
- unusually candid documentation of limits, and a substantial internal test
  corpus (C, conformance, property, differential, red-team, fuzz, soak).

The parity gap is mostly **outside the C engine**:

1. **Distribution and adoption.** Nothing is published to PyPI, crates.io, npm
   or a container registry. The Python platform is not packaged at all. A new
   user needs a source checkout and a C toolchain to start.
2. **Identity-aware enforcement.** The MCP proxy is stdio-only with one fixed
   agent id; the sidecar is plain HTTP with no inbound authentication; there is
   no OIDC/JWT/SPIFFE identity mapping, no downstream credential broker, and
   the admin/reload endpoint is unauthenticated. This is the central capability
   of current agent gateways such as Okta Agent Gateway, AWS Bedrock AgentCore
   Gateway and Microsoft Agent Governance Toolkit.
3. **Production robustness.** Decisions through the default `yogc` engine are
   serialized behind one lock per engine process; caches, rate limits, approvals
   and audit are process-local or file-local; multi-replica consistency, load,
   partition and long-duration tests do not exist. The Kubernetes manifest uses
   an `emptyDir` for audit data and `yog-sidecar:latest`.
4. **Assurance.** There is no independent security review, no continuous
   fuzzing, only two C fuzz targets (no fuzzing of the sidecar/gateway/MCP/bundle
   parsers), WASM CI is non-blocking, and the recorded cross-engine benchmark
   tables predate the index. Two documents contradict each other, and an older
   security review in `docs/` records unresolved failures and skipped tests.

**Strategic recommendation:** do not try to become a general-purpose OPA
replacement or a full identity provider. Win the narrower category:

> A fast, deterministic, self-hosted policy and approval PDP with a
> production-grade MCP enforcement gateway, schema-first policy authoring, and
> auditable operations.

Cedar/OPA/OpenFGA parity should be judged by an explicit agent-authorization
scenario suite, not by matching every feature of every neighbour. Use Cedar as
an import/migration bridge; integrate identity, secrets and SIEM rather than
rebuilding them.

---

## 2. What "equal in use case and robustness" should mean

There are three different bars. Conflating them leads to endless feature work.

| Bar | Meaning | Practical definition |
| --- | --- | --- |
| **Pilot-competitive** | A security team can try YOG on a real internal agent in weeks, safely | Install without a compiler; real IdP + MCP tools; durable approvals and audit; 3 replicas; load/fault evidence; independent review; no open critical/high findings |
| **Parity with category leaders** | A buyer can choose YOG instead of Cedar/OPA-backed agent gateways or identity-native gateways for agent tool authorization | Above, plus schema/entities/relations, policy lifecycle/control plane, multi-language SDKs, verified integrations, live-agent evaluation and reproducible benchmarks |
| **Category leadership** | YOG defines the category | Formal verification of the core, benchmark leadership on agent workloads, large ecosystem, standards/community governance |

What to build, integrate and deliberately not build:

| Build in YOG | Integrate (do not own) | Deliberately defer / non-goal |
| --- | --- | --- |
| Deterministic decision semantics and limits | OIDC/OAuth identity provider (Keycloak, Entra, Okta, Cognito) | Full Rego / general-purpose policy language |
| Agent policy model: tools, arguments, risk, approvals, obligations, time, delegation | Secrets manager / vault and OAuth token exchange for downstream credentials | Full Zanzibar-scale relationship store (reuse OpenFGA/SpiceDB if needed) |
| MCP policy enforcement gateway (stdio + Streamable HTTP) | SIEM, object-lock storage, tracing backends | LLM content moderation, prompt-firewall classifiers |
| Policy bundles, schema validation, analysis, tests, traces | Postgres/Redis for shared state, rate limits, approvals | Model gateway / LLM proxy |
| Reference approval workflow and audit evidence | Existing API gateways / service mesh for L7 routing, mTLS termination | Becoming a general IdP or HR/role system |

---

## 3. Baseline at a glance

Reported by the repository's verification records (latest full recorded run:
2026-12-07; not independently rerun for this assessment):

- C11 engine, frozen C ABI 1.0, `yogc` CLI, Python/Rust/WASM bindings.
- C test suite, conformance, property oracle, differential harness, exhaustive
  small-model differential (39,384 comparisons), and a second differential run
  (2,393 comparisons).
- Recorded platform run: 1,273 passed / 5 skipped; red-team suite: 95 tests;
  soak: 2,000 decisions in CI, 20,000 nightly; 2 libFuzzer targets, 30-60 s per
  PR and 10 minutes per target nightly.
- CI spans Linux, Windows and macOS; container smoke test and real-engine
  HTTP/MCP/LangChain/OpenAI Agents/Claude Agent SDK contract tests run in CI.
- Offline AgentDojo/InjecAgent interception, OWASP Agentic scenarios, temporal/
  flow projections and an OpenFGA translation benchmark exist.
- Distribution: release workflow builds archives, wheels and a WASM tarball on
  tag, plus Cosign signing and SBOM, but the 1.0 freeze checklist still shows
  packages unpublished and external gates open.

### 3.1 Evidence-quality problems to fix before asking anyone to compare YOG

These are not just cosmetic; buyers and reviewers read contradictions as
robustness signals.

- `docs/OPERATIONS.md` says "Trace export is not implemented"; the changelog and
  `yog_platform/telemetry.py` say OTLP trace export was added.
- `docs/API_REFERENCE.md` documents `POST /v1/reload`; the sidecar serves
  `POST /v1/policy/reload`.
- `docs/BETA_PROGRAMME.md` tells beta users to run
  `python -m yog_platform audit verify <path>`; the CLI has no `audit` command.
- `docs/SECURITY_REVIEW_2026-12.md` records 29 passed, 66 skipped, 6 failed and
  10 errors when the native engine was unavailable, and has no resolution
  section. Later logs claim a green suite; a reader cannot tell which statement
  is current.
- `docs/ROADMAP.md` says OpenTelemetry traces are not implemented in one table
  row while other docs say they are.
- The current working tree can contain untracked debug artifacts and a local
  `yog/__init__.py` package shadow; fresh-clone and CI baselines must be
  separated from local experiments.

**Action:** establish one generated/versioned evidence index, delete or mark
superseded documents clearly, and make CI the source of truth for test counts.
Do this before a public parity launch.

---

## 4. Capability scorecard

Judgement from repository evidence and public documentation. Scale:
**absent -> prototype -> single-node usable -> production -> leading**.

| Capability | YOG today | Category bar | Gap severity |
| --- | --- | --- | --- |
| Deterministic PDP semantics, obligations, fail-closed limits | Single-node usable; well tested | Cedar/OPA production cores | **Low** (keep) |
| Typed JSON request safety / fact-forging resistance | Single-node usable | OPA/Cedar typed contexts | **Low-medium** |
| Policy schema, entities, attributes, relationship hierarchy | Prototype / partial | Cedar schema + entities; OpenFGA ReBAC | **High** |
| Native time/history, aggregation, modules/composition | Prototype outside core | OPA/Cedar expressions; host projections elsewhere | **High** |
| Analysis / equivalence / diff | Prototype, bounded or fragment-only | Cedar SMT analysis; OPA/Regal tooling | **Medium-high** |
| MCP enforcement | Prototype: stdio proxy, one agent | Gateways: HTTP+stdio, aggregation, auth, catalogs | **Critical** |
| Agent/user identity and delegation | Prototype facts supplied by host | Identity-native gateways: OIDC/JWT, user+agent identity, revocation | **Critical** |
| Credential isolation / brokering | Absent; documented as a deployment rule | Short-lived downstream tokens, gateway-injected credentials | **Critical** |
| Human approvals | Primitive token manager; no service/UI | Durable approval workflows, SSO, notifications | **High** |
| Audit and observability | Prototype: local hash chain, metrics, logs, OTel hooks | SIEM export, WORM, SLOs, alerting, compliance evidence | **High** |
| Multi-replica / HA / shared state | Absent | Stateless replicas, shared stores, tested partitions | **Critical** |
| Sidecar/gateway security posture | Prototype: plain HTTP, no inbound auth, unauthenticated admin reload | TLS/mTLS or hardened proxy, admin isolation, authn/authz | **Critical** |
| Packaging and distribution | Build-from-source; unpublished | Registries, signed images/charts, one-command install | **Critical** |
| Multi-language platform SDKs and framework coverage | Partial bindings; Python-centric platform | TypeScript/Go/Java/.NET SDKs, broad agent frameworks | **High** |
| Assurance: audit, fuzzing, formal methods | Internal tests, bounded fuzz, no external review | Continuous fuzzing, external audit, Cedar-style proof/analysis | **Critical** |
| Live evidence and benchmarks | Offline interception only; pre-index comparison tables | Live ASR, current benchmark rerun, case studies | **High** |

The pattern is clear: **the core is not the bottleneck**. Platform, enforcement,
operations and evidence are.

---

## 5. Gap analysis and required work

### P0-A. Make YOG installable as a product

**Current evidence**

- Root `pyproject.toml` packages only `yog_ref` (`yog-engine`), the Python
  binding package is `yog-policy`, and `yog_platform` has no package/install
  target. `python -m yog_platform` requires the source tree.
- The Python wheel's `setup.py` builds the shared library with CMake at install
  time, so a compiler toolchain is needed; release wheels are built per OS but
  not published.
- The quickstart explicitly says there is no package index and starts from a
  checkout plus C compiler.
- No official container image in a public registry and no Helm chart; the only
  manifest uses `yog-sidecar:latest`.

**Required work**

1. Define and document the product/package identities (engine, platform CLI,
   gateway, bindings). End the collision between the `yog/` source directory,
   the Python binding `yog` and the root `yog-engine` package.
2. Build prebuilt wheels for Linux x86_64/aarch64 (manylinux and preferably
   musllinux), macOS arm64/x86_64 and Windows; include `yog_platform` and the
   compiled library in a single installable platform package/CLI.
3. Publish signed immutable artefacts from tags: PyPI, crates.io, npm, GHCR
   images, Helm chart, SBOM and provenance/checksums. Add automated clean-OS
   install tests.
4. Provide one-command local onboarding: `yog demo` or a Compose stack with an
   IdP, the gateway, two MCP servers and sample policies; shadow mode first.
5. Keep source builds for contributors, but never require them for users.

**Done when:** a developer on a clean OS (no compiler) installs the full
platform, starts a working policy + sidecar/gateway with a real MCP tool and
gets ALLOW/DENY/REQUIRE_APPROVAL in under 10 minutes; published artefacts are
reproducibly built from a tag and upgrade from the previous release is tested.

---

### P0-B. Build an identity-aware enforcement plane (the biggest use-case gap)

**Current evidence**

- `yog_platform/mcp_proxy.py` is a stdio JSON-RPC relay. It rejects batched
  tool calls, takes a fixed `agent_id`, has no OAuth/OIDC validation, no
  Streamable HTTP/SSE transport, no multi-server aggregation and no upstream
  credential handling.
- `yog_platform/sidecar.py` is `ThreadingHTTPServer` over plain HTTP. There is
  no inbound authentication or TLS; `/v1/check`, `/v1/policy`,
  `/v1/policy/reload`, `/metrics` and `/healthz` are all unauthenticated.
  `trusted_bundle_dir` restricts file reload to a directory, but does not
  authenticate the caller.
- `Gateway` accepts trusted `Principal` facts from a `principal_provider`; it
  does not authenticate the agent, validate a token, or hold downstream
  credentials.
- `ApprovalManager` is an in-process token primitive, not an approval service
  with an authenticated approver surface.
- The threat model says "the approval endpoint authenticates the approver" and
  "agent holds no downstream credentials", but those are deployment rules the
  repository does not implement as a gateway capability.

**Competitor direction (public, 2026):** identity-native gateways (Okta Agent
Gateway, AWS AgentCore Gateway/Identity, Microsoft Agent Governance Toolkit)
authenticate user and agent, broker short-lived downstream credentials, check
policy per tool call and aggregate remote MCP servers. The MCP 2026-07-28
authorization specification requires protected-resource metadata, audience-bound
tokens (RFC 8707 `resource`), and explicitly forbids token passthrough.

**Required work**

1. **Reference gateway runtime.** Build a production HTTP/MCP gateway in a
   production runtime (Go or Rust; keep Python for tooling/tests and C for the
   engine). Support MCP stdio and Streamable HTTP, sessions, SSE/streaming,
   cancellation, multiple upstream MCP servers, tool namespacing and filtered
   `tools/list`. Do not rely on a subprocess-per-decision architecture.
2. **Inbound identity.** OIDC/JWT validation (issuer, audience/resource,
   expiry, not-before, JWKS rotation), optional mTLS; map claims to trusted
   `user`, `agent`, `tenant`, `scopes`, `acting_for` and delegation facts.
   Reject tokens that do not name both agent and delegating user when the policy
   requires it. Never accept agent-supplied actor/identity fields.
3. **Credential broker.** Adapters for a secret manager or OAuth token exchange/
   on-behalf-of; inject a separate short-lived downstream credential only after
   ALLOW; never expose upstream tokens to the agent and never pass through the
   caller's token.
4. **Admin plane.** Separate listener/port or network policy for reload, policy
   info and metrics; authenticate and authorize admin operations (mTLS or
   signed request); audit every reload and key change. Enforce TLS or require a
   documented trusted reverse proxy.
5. **Approval surface.** Authenticated approval API/CLI with SSO identity,
   durable pending queue, single-use tokens valid across replicas, expiry,
   separation of duties and notifications.
6. **Spec conformance tests.** Use the official MCP SDK/client/server plus a
   real IdP (Keycloak or mock OIDC with real JWT signing) in end-to-end CI.

**Done when:** the demo runs two remote MCP servers through one gateway with a
real IdP, three agent identities and delegated users; unauth requests and
unauthenticated admin calls are rejected; no downstream or caller token leaks
to the agent; every decision records user, agent, tool, policy hash and outcome;
revoking an agent or grant takes effect without restarting it.

---

### P0-C. Concurrency, HA, durable state and operational hardening

**Current evidence**

- `YogcEngine.check()` holds a single `threading.Lock` around stdin/stdout for
  the engine process. The sidecar creates one engine per loaded policy, so
  request decisions are serialized per sidecar process.
- Decision cache and rate limiter are in memory; approvals are in-memory HMAC
  records; audit is a local file with `fsync` per record under a global lock.
- A 3-replica Kubernetes deployment shares only the signed bundle and public
  key. Each replica has its own audit `emptyDir`, cache, limits and approvals,
  so replicas disagree on state and lose audit on restart.
- No TLS, NetworkPolicy, PodDisruptionBudget, anti-affinity, HPA or graceful
  drain is specified; the manifest is not applied to a cluster in CI.
- Only a bounded single-node soak exists (2,000 decisions in CI, 20,000 nightly);
  no multi-node, partition, overload or 24-hour campaign.

**Required work**

1. **Concurrent evaluation.** Use a compiled policy handle shared across
   workers with thread-safe read-only evaluation (or a pool of engine workers),
   and choose an in-process library over a single subprocess pipe for the
   gateway data path. Benchmark 1, 2, 4, 8+ cores and publish throughput.
2. **Stateless replicas with external state.** Define interfaces and reference
   adapters for approvals, rate limits, cache, revocation and audit sinks
   (Postgres/Redis/object-storage/SIEM as appropriate). Make policy reload and
   key rotation propagate consistently; design an explicit multi-replica audit
   chain/aggregation model rather than pretending local chains merge for free.
3. **Failure semantics.** Bound queues, deadlines, body sizes, concurrent
   connections and backpressure; fail closed on overload, store failure, policy
   expiry or audit loss; graceful shutdown and startup readiness distinct from
   liveness.
4. **Deployment artefacts.** Digest-pinned images, Helm chart, PDB, topology
   spread/anti-affinity, HPA, NetworkPolicy, persistent/remote audit, probes,
   non-root/read-only defaults, upgrade/rollback docs.
5. **Scale and fault tests.** Load tests at target RPS with p50/p99/p999,
   multi-replica consistency checks, rolling restart, engine crash, store
   unavailable, network partition, clock skew, policy reload under load, and a
   24-72 hour soak. Overload must produce DENY/unavailable, never ALLOW.

**Done when:** throughput scales across replicas/cores, a 3-replica deployment
survives rolling restarts and dependency faults with zero fail-open decisions,
no lost audit records, documented SLOs and reproducible load/fault reports.

---

### P0-D. Independent assurance and current evidence

**Current evidence**

- No independent security review or penetration test has been completed.
- Fuzzing covers two C targets (`fuzz_compile`, `fuzz_builtin`) for 30-60 s per
  PR and 10 minutes nightly per target; there is no continuous corpus/OSS-Fuzz
  and no fuzzing of HTTP/MCP/bundle/approval-token parsers.
- No formal proof; laws are tested over generated/exhaustive small models.
- WASM CI is non-blocking and has passed once; Windows soak is local; ARM Linux,
  musl and Intel macOS artefacts are absent.
- The only recorded cross-engine benchmark tables predate the first-argument
  index; live-model AgentDojo/InjecAgent ASR has a runner but no model run;
  live OpenFGA comparison has not been run.

**Required work**

1. Commission an independent security review and penetration test covering the
   C engine/ABI, crypto/bundles, sidecar, gateway, MCP protocol handling,
   approval replay, audit, OAuth/JWT validation and Kubernetes deployment.
   Publish a summary and fix all critical/high findings.
2. Move to continuous fuzzing (OSS-Fuzz/ClusterFuzzLite or equivalent) with
   corpus persistence and coverage reporting; add targets for JSON request
   parsing, regex/built-ins, bundle verification, approval tokens, sidecar HTTP
   parsing and MCP JSON-RPC. Add TSan (and MSan where practical) jobs.
3. Make WASM blocking; add ARM Linux/musl builds and Windows soak to CI.
4. Rerun and publish current benchmarks (post-index) at the service boundary
   against current Cedar/OPA/Casbin/OpenFGA versions, including where YOG
   loses. Define performance SLOs from a target workload, not one microbenchmark.
5. Run and publish live AgentDojo/InjecAgent ASR with defined models, prompts,
   seeds and budgets; include adaptive/held-out attacks; do not generalize from
   offline interception.
6. Reconcile all documents/claims into one evidence index; remove or explicitly
   supersede stale review and roadmap statements.

**Done when:** independent review signed off with no open critical/high
findings; continuous fuzzing and sanitizer matrix are blocking; benchmarks and
live evaluations are reproducible from a clean checkout; every public claim
points to a current evidence artifact.

---

### P1-E. Policy model and schema parity

**Current evidence**

- `SPEC.md` v2 deliberately has no compound terms; values are text, integer and
  boolean only. Lists exist only as extra arguments to `in`. No floats,
  decimals, timestamps/durations, sets/maps or null.
- No entity/attribute/relationship model or transitive hierarchy primitive;
  RBAC/ReBAC is pre-expanded into facts or rules. Cedar has schema-defined
  entities/attributes/actions and hierarchy; OpenFGA stores relations.
- No recursion or user-defined functions in the core; imports are expanded by a
  Python loader, not the C API. Temporal/history facts are platform projections,
  not native operations.
- Tool schema validation exists for gateway calls, and static analysis has
  A001-A013, but schema-aware policy validation is not Cedar-level; `compare`
  is bounded and Z3 supports only a fragment; Cedar import is a subset.
- The README already lists no native temporal/sequence operators and no
  rule/decision indexing.

**Required work**

1. **Schema v3 / world model.** Typed entities (user, agent, tool, resource,
   tenant), attributes, principal/action/resource relationships and tool input
   schema; schema validation at compile/deploy time so misspelled actions or
   undefined fields fail before traffic. Generate schema from MCP tool
   definitions where possible.
2. **Types for real policies.** At least timestamps/durations, decimals or
   integer minor-units for money, sets/ordered lists, and well-defined
   arithmetic/comparison semantics. Keep deterministic encoding and limits.
3. **Relations and hierarchy.** First-class transitive membership/ancestry or a
   standard, trusted projection from an external tuple store; avoid forcing
   every user to reimplement group closure by hand. Decide whether to partner
   with OpenFGA/SpiceDB or embed a bounded graph.
4. **Composition and time.** Standardize modules/imports and source maps in the
   engine or loader contract; provide a first-class temporal/history helper or
   native operators; support aggregation/counting needed for budgets/rate
   policies; consider user-defined functions (recursion can remain deferred).
5. **Analysis.** Complete schema-driven validation and a well-documented
   complete-or-inconclusive diff/equivalence story for the core fragment;
   broaden Cedar import/export as the migration path. Do not pretend bounded
   enumeration proves equivalence.
6. **Scenario conformance suite.** Build 30-50 real agent-policy scenarios
   (RBAC/ABAC/ReBAC, budgets, approvals, four-eyes, time windows, delegation,
   data classification/taint, destructive tools, multi-tenant isolation) and
   require expressiveness, schema validation and migration tests to pass.

**Done when:** the scenario suite is expressible without host-specific hacks,
policies fail fast on schema errors, common Cedar policies import/export
losslessly or are rejected with line-precise reasons, and analysis results are
explicit about completeness.

---

### P1-F. Policy lifecycle, control plane and approval UX

**Current evidence**

- Policy lifecycle is CLI/API-only: keygen/build/verify, bundle load/reload,
  directory/HTTP sync. No control plane, environment promotion, review
  workflow, canary or UI.
- No approver service/UI/notifications; approvals are created/consumed inside a
  Python process.
- Tooling includes formatter, linter, test runner, diff/compare, REPL, LSP and
  syntax highlighting, but no browser playground or debugger UI.

**Required work**

- Control-plane API/CLI with policy repositories, tests, lint, signed bundles,
  environments/channels, shadow-to-enforce promotion, rollback and policy-change
  audit. Add an optional self-hosted UI; keep API-first for automation.
- Durable approval service with SSO authentication, role checks, notifications
  (Slack/Teams/email/webhook), expiry, separation of duties, idempotency and
  evidence export.
- Web playground and trace/explain view for policy authors; VS Code debugging;
  versioned policy packages/templates.
- Bundle distribution through OCI registries/CDN with sync status, key-rotation
  automation and fail-closed policy-expiry behavior.

**Done when:** an admin can take a policy from PR to shadow to enforce and roll
back, with every step audited; an approver authenticates via the IdP and
approves from a durable queue; no admin action requires SSH or editing a file.

---

### P1-G. Observability, operations and compliance evidence

**Current evidence**

- Prometheus metrics, OPA-shaped decision logs and OTLP metrics/traces exist,
  but there are no packaged dashboards, alert rules, SIEM connectors, documented
  SLOs, retention automation or compliance mappings. Audit is a local JSONL file.
- Docs are inconsistent about trace support (see section 3.1).

**Required work**

- End-to-end W3C trace context and correlated logs/metrics/audit; dashboards
  and alerts for deny spikes, approval backlog, policy expiry, audit lag,
  engine/store failures, latency and saturation.
- Durable audit shipping to SIEM/object-lock/WORM storage, redaction/PII
  controls, retention/legal hold, periodic chain checkpoints anchored outside
  the host, and export APIs.
- Runbooks, on-call, capacity planning, backup/restore and upgrade/rollback
  drills. Compliance mappings (SOC 2, ISO 27001, NIST AI RMF, EU AI Act) only
  after controls and evidence exist.

**Done when:** an operator can answer "who did what, under which policy, and
why" from an external SIEM within seconds, alerting works during fault tests,
and audit integrity can be verified against an external checkpoint after host
loss.

---

### P1-H. Ecosystem, SDKs and developer experience

**Current evidence**

- Real integrations verified for Python LangChain, OpenAI Agents SDK, Claude
  Agent SDK hook contract and Claude Code hook; Rust `GuardedTool`; WASM wrapper
  passed once. No official TypeScript/Go/Java/.NET server SDKs, no broadly
  verified agent-framework catalogue, no published docs site/playground.
- No package index publication; the quickstart is checkout-based.

**Required work**

- Choose SDK priorities from design-partner demand; likely TypeScript/Node, Go
  and Java/.NET after Python. Publish idiomatic clients for the gateway/admin
  APIs and embeddable engine bindings.
- Verify integrations for the frameworks buyers actually use (LangGraph,
  CrewAI, AutoGen, Google ADK, Vercel AI SDK, MCP hosts such as Claude Code,
  Cursor, Copilot, plus the existing set), with runnable examples and CI.
- Terraform provider/Helm chart, hosted docs, examples gallery, interactive
  playground, migration guides from Cedar/OPA and a clear support/versioning
  policy.

**Done when:** the top five frameworks and three server languages have tested
quickstarts, published packages and upgrade tests; docs are versioned and
searchable.

---

### P2-I. Evaluation, community and formal assurance

- Publish live-model ASR and held-out/adaptive attack evaluations; sponsor an
  external design-partner pilot and case study.
- Re-run benchmarks on current versions and at the service boundary; publish
  methodology and negative results.
- Consider machine-checked proof or a verified core only after the security
  review, continuous fuzzing and schema work; it is a differentiator, not the
  first blocker for adoption. Cedar's Lean proof is one component of its
  advantage, not the only reason people use it.
- Build contributor/community infrastructure (governance, roadmap, good-first
  issues, release cadence, security advisories); CNCF-style governance is a
  later option if neutrality matters to buyers.

---

## 6. First 90 days: recommended sequence

The sequencing matters: packaging and identity/MCP enforcement unlock users;
robustness work then validates the new network-facing surface, not just the old
C core.

### Weeks 0-2: decide and stabilize

- Pick the wedge and confirm it with 2-3 design partners (internal agent teams
  using MCP tools).
- Clean the working tree and freeze a fresh baseline commit/CI run; triage
  untracked debug files and any package-shadow files.
- Reconcile docs/claims (section 3.1); replace stale evidence with one index.
- Write decision records/RFCs: production runtime choice (Go or Rust), package
  layout, schema v3 direction, identity/MCP gateway architecture, HA/state
  contract, threat model for network services.
- Stop-the-bleed fixes: protect admin/reload endpoints, publish a secure
  deployment guide (TLS/auth proxy in front until native support lands), fix
  engine concurrency plan, add missing docs warning that sidecar auth/TLS is
  absent.
- Recruit the independent reviewer/pen-test scope and name a security owner.

**Exit:** approved target matrix, architecture RFCs, clean baseline, partner
list, review scope.

### Weeks 2-6: installable and enforceable preview

- Publish preview packages/container/chart from a tag (not necessarily a 1.0
  stability promise).
- Ship the reference gateway MVP with stdio + Streamable HTTP MCP, multi-server
  aggregation, OIDC/JWT identity and downstream credential injection for at
  least one vault/IdP path.
- Add sidecar admin auth, reverse-proxy/TLS support, concurrent engine
  evaluation, bounded worker pool and timeouts.
- Add durable approval/audit/rate-limit interfaces with at least one reference
  backend; add Kubernetes production shape (digest image, PDB, NetworkPolicy,
  probes, remote/persistent audit).
- One-command demo: IdP + gateway + two MCP servers + shadow mode.
- Start platform/protocol fuzzing and CI load smoke.

**Exit:** clean-machine user can run the demo; authenticated identity flows to
decisions; no serialized single-engine bottleneck; preview artifacts signed and
install-tested.

### Weeks 6-12: pilot-grade evidence

- Complete independent security review/pen test on the preview; fix
  critical/high/critical-adjacent findings.
- Run continuous fuzzing and sanitizer matrix, 24-hour multi-replica soak, load
  at target RPS, fault injection (crash, store down, partition, policy expiry,
  rolling restart).
- Rerun benchmarks post-index at service boundary; run live AgentDojo/InjecAgent
  with defined models/budgets.
- Ship schema/entity/relationship MVP and broader Cedar import for design
  partner scenarios; add approval queue/UI/CLI with SSO.
- Start 14-day design-partner pilots in shadow mode, then enforce low-risk
  tools.
- Publish a pilot evidence report with SLOs, known limits, and every failed
  benchmark/attack scenario.

**Exit:** pilot-competitive gate met (section 7); decision whether to continue
to full parity roadmap.

### Months 4-6: parity features

- Control plane + web playground; entity hierarchy/relations completed;
  temporal/aggregation/modules completed; TS/Go/Java SDKs and more framework
  integrations; SIEM/OTel dashboards and compliance mapping; MCP gateway
  hardening across transports and identity providers; public benchmark and
  case studies. Then, if justified, formal verification/analysis work.

---

## 7. Parity gates

### Gate A: Pilot-competitive (target: end of 90 days)

- [ ] Clean-OS install of platform + gateway in < 10 minutes without a compiler.
- [ ] Published signed packages and container image; SBOM/provenance; upgrade test.
- [ ] Real IdP + two MCP servers (stdio and Streamable HTTP); OIDC/JWT audience
      validation; user+agent identity; no token passthrough.
- [ ] Downstream credential broker for one real secret manager/IdP path;
      short-lived credentials; revocation effective without restart.
- [ ] Admin/reload/metrics endpoints authenticated and isolated; TLS supported
      natively or by documented, tested trusted proxy.
- [ ] 3 replicas share approvals/rate limits/revocation; audit survives restart
      and is verifiable from an external checkpoint/SIEM.
- [ ] Concurrency and throughput scale; documented p50/p99/p999 at target RPS;
      overload and dependency faults never fail open.
- [ ] Independent security review signed off; no open critical/high findings.
- [ ] Continuous fuzzing (C + protocol) and ASan/UBSan/TSan gates; 24h soak passed.
- [ ] Offline and live-agent evaluations reproducible; current benchmark report,
      including losses.
- [ ] Two external teams complete a 14-day shadow/enforce pilot; docs/evidence
      consistent and current.

### Gate B: Parity with category leaders (months 4-6+)

- [ ] All Gate A items.
- [ ] Schema v3 with entities/attributes/relations and compile-time validation.
- [ ] 30-50 real agent-policy scenarios expressible without host-specific hacks;
      time/history, aggregation and modules supported or standardized.
- [ ] Control plane with environment promotion, shadow->enforce, rollback,
      policy-change approval and audit; web playground.
- [ ] Durable approval workflow with SSO, notifications, separation of duties.
- [ ] At least TS/Go/Java/.NET SDK coverage and top-five agent framework
      quickstarts verified in CI.
- [ ] SIEM/OTel dashboards, alerts, SLOs and compliance evidence mapping.
- [ ] Current reproducible benchmarks against Cedar/OPA/OpenFGA/Casbin on agent
      workloads and at service boundary; live ASR published.
- [ ] Public docs site, migration path from Cedar/OPA, release/security cadence.

---

## 8. Prioritized starting backlog

Sizes are rough engineering effort (S <= 1 week, M = 2-4 weeks, L = 4-8+ weeks
for one experienced engineer; identity/security work needs review time).

| ID | Priority | Item | Size | Depends on | Acceptance signal |
| --- | --- | --- | --- | --- | --- |
| U1 | P0 | Baseline, docs/claims reconciliation, evidence index, worktree cleanup | S | - | one current source of truth; fresh CI baseline |
| U2 | P0 | Protect admin/reload; document/implement TLS+mTLS path | M | U1 | unauth admin rejected; secure deployment test |
| U3 | P0 | Package identities, platform wheel/CLI, prebuilt wheels, publish preview | L | U1 | clean-OS install without compiler |
| U4 | P0 | Signed image/Helm chart with production probes, PDB, NetworkPolicy, remote audit | M | U3 | chart smoke test on cluster/kind |
| U5 | P0 | Concurrent engine evaluation + worker pool + timeouts/backpressure | M | U1 | throughput scales with cores; no fail-open on overload |
| U6 | P0 | Gateway runtime: stdio + Streamable HTTP MCP, multi-server aggregation, sessions | L | U5 | official MCP SDK e2e tests pass |
| U7 | P0 | OIDC/JWT inbound auth, identity/delegation mapping, admin authz | M | U6 | real IdP e2e; audience/issuer/expiry negative tests |
| U8 | P0 | Downstream credential broker (secret manager + OAuth exchange path) | L | U7 | agent never sees upstream token; revocation test |
| U9 | P0 | Durable approval service/CLI/UI + shared rate-limit/revocation stores | L | U3,U7 | approve/deny from IdP user; works across replicas |
| U10 | P0 | Durable/multi-replica audit sink and external checkpoints + SIEM export | L | U3 | restart/replica test verifies audit; no lost records |
| U11 | P0 | Independent security review/pen test | External | U6-U10 | report published; critical/high closed |
| U12 | P0 | Continuous fuzzing + protocol fuzz targets + TSan/MSan matrix | M | U1 | OSS-Fuzz/ClusterFuzzLite integrated; coverage tracked |
| U13 | P0 | Load/fault/chaos/24h soak harness and SLO report | M | U5,U9,U10 | reproducible report; zero fail-open |
| U14 | P0 | Post-index/service benchmark rerun + live AgentDojo/InjecAgent run | M | U1 | published report incl. losses and model/budget details |
| U15 | P1 | Schema v3/entities/relations RFC and MVP + scenario conformance suite | L | U1 | schema rejects invalid policies; 15+ scenarios pass |
| U16 | P1 | Temporal/aggregation/modules design + MVP; broader Cedar migration | L | U15 | design-partner scenarios pass |
| U17 | P1 | Control plane + web playground + approval UX polish | L | U9 | policy promote/rollback and approve via UI/API |
| U18 | P1 | TypeScript/Go SDKs + top-five framework integrations | L | U6,U7 | published packages with CI quickstarts |
| U19 | P1 | Docs site, migration guides, dashboards/alerts, compliance mapping | M | U1,U10 | versioned docs; alert drill; evidence pack |

**Do not start U15/U16 before U3-U8 are underway.** More language features
without an installable, identity-aware, concurrent enforcement path will not
close the competitive gap.

---

## 9. Risks and non-goals

- **Scope explosion.** Chasing OPA/Cedar/OpenFGA feature parity feature-by-feature
  will delay the wedge. Keep the 30-50 agent scenario suite as the contract.
- **Security surface growth.** Adding HTTP/OAuth/MCP/admin services creates a
  much larger attack surface than the current C core. Every new surface needs
  its own threat model, fuzzing, auth tests and external review before it is
  sold as production-ready.
- **Performance regression.** Schema/entity features and shared state can add
  latency. Keep a benchmark gate on the agent workload, not just microbenchmarks.
- **Dual/parallel implementations.** The Python reference engine, C engine,
  pure-Python test shadow and WASM build must have one conformance corpus and
  clear ownership; stale local files must not shadow installed packages.
- **Operational overclaim.** A single-node file-backed audit and local approval
  manager must not be marketed as HA or enterprise-grade. State limits next to
  every claim.
- **Non-goals for the first parity phase.** Full Rego compatibility, general
  LLM guardrails (content moderation/PII classification), model routing, being
  an identity provider, Zanzibar-at-scale storage, formal proof before external
  review and continuous fuzzing.

---

## 10. Bottom line

YOG's engine and internal validation are good enough to build on. To be
competitive it must stop being primarily a **repository with an engine** and
become an **installable, identity-aware enforcement product with current,
independent evidence**. The critical path is:

1. clean baseline, honest docs and installable packages;
2. authenticated, credential-isolating MCP gateway with real OAuth/OIDC and
   durable approvals;
3. concurrent, multi-replica operation with durable audit/state;
4. independent security review, continuous fuzzing, load/fault/soak proof and
   live-agent evaluation;
5. then schema/entities, control plane, SDKs and ecosystem.

Until items 1-4 are complete, claims of parity with Cedar/OPA/OpenFGA or with
identity-native agent gateways are not supportable; after them, YOG has a
credible, differentiated position as the small, deterministic, auditable
policy layer purpose-built for agent tool calls.
