# YOG — Final B.Tech Presentation Content (19 Slides)

**Deck title:** YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use  
**Structure source:** `C:\Users\Dell\Downloads\Slides content.txt` (19-slide template)  
**Repo source of truth:** https://github.com/yog-AGuardrailSystem/yog_engine  
**Evidence baseline:** `main` at `d671adb` (18 Dec 2026) plus the CPU-only agent-security benchmark branch `feat/agent-security-cpu-bench` at `553cd87` (20 Dec 2026). Verify every number against the repo before final export.

> **Honesty rule for this deck:** showcase the working product and evidence strongly, but never turn an offline benchmark into a live-LLM ASR result, never claim a publication/patent/competition result that is not documented, and keep the “experimental, not production-ready” boundary visible where it matters. Items in `[[PLACEHOLDER: ...]]` must be confirmed or removed before presentation.

---

## Slide 1 — Title

**On-slide text**

- Faculty of Engineering and Technology
- Department of Computer Science and Engineering
- **B.Tech Pre-Final Project Presentation on**
- **YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use**
- Group No.: `[[PLACEHOLDER: group number as per Excel sheet]]`
- Team members: `[[PLACEHOLDER: Name 1 — Reg. No.]]`, `[[PLACEHOLDER: Name 2 — Reg. No.]]`, `[[PLACEHOLDER: Name 3 — Reg. No.]]`, `[[PLACEHOLDER: Name 4 — Reg. No.]]`
- Mentor: `[[PLACEHOLDER: Guide Name]]`, `[[PLACEHOLDER: Professor / Associate Professor / Assistant Professor]]`
- December 2026

**Visual / layout instruction**

- 16:9 title slide with a deep navy-to-teal gradient, subtle circuit/shield line motif, and the university logo placeholder at top.
- Keep the title large (36–44 pt), white on dark; team details in a clean 2×2 grid. Avoid stock “robot” clip art; use a minimal gate/shield/decision-flow visual.
- Add a small footer: “Repository: github.com/yog-AGuardrailSystem/yog_engine”.

**Speaker notes**

“Good morning. Our project is YOG — a deterministic policy decision point for AI agents that call tools. Before an agent runs a shell command, writes to a database, calls an API or moves money, it asks YOG; YOG answers ALLOW, DENY or REQUIRE_APPROVAL with a reason and obligations. YOG never executes the tool itself.”

**Source / claim check:** README.md; project title is a suggested formal title — confirm with guide.

---

## Slide 2 — Outline

**On-slide text**

1. Problem Statement & Motivation
2. Objectives
3. Existing System
4. Proposed System
5. System Architecture / Block Diagram
6. Implementation and Testing Approach
7. Result Analysis and Discussions (2 slides)
8. HPAI Lab Requirement Details and Impact Analysis
9. Sustainable Development Goals (SDGs)
10. Live Demonstration
11. Conclusion
12. Future Scope
13. Project Outreach, Innovation and Professional Impact
14. References
15. Thank You

**Visual / layout instruction**

- Two-column numbered roadmap with 15–16 compact items; use 4 color-coded sections: Problem & Design (1–5), Implementation & Evidence (6–8), Impact & Demo (9–11), Closure (12–15).
- Use simple line icons; highlight the current section in the footer of later slides.

**Speaker notes**

“The presentation follows the problem, the system we built, the evidence we gathered, and the impact and next steps.”

---

## Slide 3 — Problem Statement and Motivation

**On-slide text**

**Problem Statement**
AI agents increasingly execute shell commands, database writes, API calls and payments, but they lack a lightweight, deterministic and auditable authorization layer that decides **before each tool call** and can require human approval. General-purpose policy engines do not combine agent-specific outcomes, obligations, fail-closed request handling and practical enforcement in one small stack.

**Motivation**
Indirect prompt injection and over-privileged tool use can turn a helpful agent into a security risk; organisations need fast, reproducible guardrails that keep humans in the loop and produce evidence for every decision.

**Why this matters now**
- Tool-using agents are moving from demos to real workflows (MCP tools, plugins, enterprise APIs).
- Prompt injection is a documented attack class against LLM-integrated applications (Greshake et al., 2023; AgentDojo, 2024; InjecAgent, 2024).
- Security teams need **ALLOW / DENY / REQUIRE_APPROVAL**, reasons, obligations and audit trails — not just a boolean.

**Visual / layout instruction**

- Left panel: “Agent → tool call → missing gate” problem illustration with a red risk marker.
- Right panel: “YOG gate” showing the three outcomes and a small audit/approval icon.
- Bottom strip: three small citation chips (Greshake 2023; AgentDojo 2024; InjecAgent 2024).

**Speaker notes**

“Agents are no longer just answering questions; they are calling tools. The hard question is: who decides whether a tool call is allowed, before it happens? Existing engines are powerful, but they were not designed around an agent’s three-way decision — allow, deny, or ask a human — with obligations and a replayable audit trail.”

**Source / claim check:** README.md; docs/COMPARISON.md; AgentDojo and InjecAgent papers; docs/AGENT_SECURITY_REPORT.md.

---

## Slide 4 — Objectives

**On-slide text**

**Four key objectives**

1. **Design and implement a deterministic policy language and decision engine** for AI-agent tool calls: `ALLOW`, `DENY`, `REQUIRE_APPROVAL`, obligations, deny-override, default deny and fail-closed limits.
2. **Build an enforcement platform around the engine** — gateway, MCP proxy, HTTP sidecar, signed policy bundles, hash-chained audit log, approvals, extractors and agent-framework integrations.
3. **Validate correctness, security and performance** through independent oracles, conformance/property/differential tests, sanitizers, fuzzing, red-team tests, soak tests and same-runtime benchmarks against Casbin, Cedar and OPA.
4. **Evaluate agent-security usefulness and prepare the project for research/outreach** using offline AgentDojo/InjecAgent/OWASP Agentic AI/info-flow benchmarks, reproducible CPU-only artefacts, documentation and a manuscript/submission plan.

**Visual / layout instruction**

- Four numbered vertical cards or a 2×2 grid; each card has an icon (language/engine, platform/shield, test/chart, paper/outreach) and a one-line measurable outcome beneath.
- Bottom ribbon: “Measured outputs: C11 engine • enforcement platform • 12,600 compared decisions with 0 unexpected mismatches • offline agent-security suite”.

**Speaker notes**

“Our four objectives cover the language and engine, the enforcement platform, rigorous validation, and the path from engineering artefact to research evidence and outreach.”

**Source / claim check:** README.md; docs/CORRECTNESS.md; docs/AGENT_SECURITY_REPORT.md; docs/ROADMAP.md.

---

## Slide 5 — Existing System (Summary of Literature Survey)

**On-slide text**

| Paper details (Title, Year) | Approach | Result Analysis | Gap / Challenges |
|---|---|---|---|
| **Cedar: A New Language for Expressive, Fast, Safe, and Analyzable Authorization** (Cutler et al., 2024; Disselkoen et al., 2024) | Rust authorization language; Lean-verified model; SMT-based analysis; default-deny with `forbid` over `permit`. | Fast and analyzable; strong formal assurance; in our pre-index Windows snapshot Cedar was faster on large deny/join; post-index Linux run favours YOG on this corpus, so no general speed claim. | No built-in `REQUIRE_APPROVAL` or obligations; not agent-tool-specific; no shell/SQL/HTTP extractors or approval workflow. |
| **Open Policy Agent / Rego** (CNCF; OPA docs; benchmark v1.22.4) | General-purpose declarative policy over JSON; mature ecosystem; CLI, library and server modes. | Very flexible; prepared-query load on large Linux corpus was ~0.8 ms vs ~33–37 ms for YOG — a measured YOG loss. Warm in-process YOG was faster on our generated corpus. | No built-in third outcome or obligations; general-purpose complexity; heavier setup for simple agent guardrails. |
| **OpenFGA / Zanzibar-style authorization** (Pang et al., 2019; OpenFGA docs) | Relationship-based access control (ReBAC) over a tuple graph; scalable authorization model. | Excellent for user–object relationship queries at scale; 900-request translation check against a local evaluator had 0 mismatches. | No deny-by-default decision contract; not designed for per-call tool arguments, approval outcomes or obligations; no live server comparison yet. |
| **Casbin** (Casbin docs; benchmark v1.43.0) | Model + policy files; RBAC/ABAC-style enforcement library. | Simple and widely used; in CPython same-runtime tests YOG was faster on every measured row. Standard model could not express the numeric clearance clause: 147/900 expected mismatches on `full` profile. | Expressiveness limit for numeric/attribute conditions without custom functions; no approval/obligations/agent guardrails. |
| **AgentDojo** (Debenedetti et al., 2024) | Dynamic benchmark with 97 realistic benign tasks and 629 security cases for prompt-injection attacks and defenses. | Useful for evaluating agent defenses, not a policy engine; our offline replay of ground-truth calls ran 26/27 injection tasks (one has no ground-truth calls) and intercepted 25/26 measurable tasks (96.2%) with 100% assisted utility. | Does not measure a policy engine’s latency or enforcement; live attack-success-rate needs a model in the loop. |
| **InjecAgent** (Zhan et al., 2024) | Benchmark for indirect prompt injection in tool-integrated LLM agents; 1,054 base cases + enhanced variants. | Shows agents are vulnerable to indirect prompt injection; our offline replay of 1,054 base cases achieved 100% user utility, 0 benign false positives and 100% case interception. | Supplies tool names, not attacker arguments; tool-level least privilege leaves plain read-only calls open (addressed by provenance profile in our work). |

**Visual / layout instruction**

- Use a clean 4-column table with a highlighted “Gap / Challenges” column. Font 10.5–11 pt; alternate row shading.
- Put a small legend: “Green = YOG capability; Amber = measured trade-off; Red = gap not claimed solved.”
- Add a footer: “Sources: docs/COMPARISON.md; docs/BENCHMARKS.md; docs/AGENT_SECURITY_REPORT.md”.

**Speaker notes**

“We studied general authorization engines and agent-security benchmarks. Cedar gives strong formal assurance but has no built-in approval outcome or obligations. OPA is general and mature, and its prepared-query load is faster than YOG’s on large policies. OpenFGA is excellent for relationship authorization, not per-call tool arguments. Casbin is simple but its standard model cannot express the numeric clearance clause. AgentDojo and InjecAgent expose the prompt-injection risk; they are benchmarks, not policy engines. YOG’s niche is the agent-facing decision point with three outcomes, obligations and fail-closed enforcement.”

**Source / claim check:** docs/COMPARISON.md; docs/BENCHMARKS.md; benchmarks/results/linux/comparison.md and boundaries.md; docs/AGENT_SECURITY_REPORT.md; arXiv records for Cedar, AgentDojo, InjecAgent, Zanzibar.

---

## Slide 6 — Proposed System

**On-slide text**

**YOG in one sentence**  
A deterministic **policy decision point (PDP)** for AI-agent tool calls: the agent asks before acting; YOG returns **ALLOW / DENY / REQUIRE_APPROVAL** with a reason and obligations; **YOG never executes tools**.

**Three pillars**

| Pillar | What we built | Why it is novel / useful |
|---|---|---|
| **1. Decision engine (C11)** | Lexer → parser → semantic checks (C0–C9) → clause-table IR → evaluator/VM → C ABI + `yogc`; typed JSON requests; built-ins (`matches`, `glob`, `under`, `cidr`, etc.); bounded evaluation and fail-closed limits; first-argument fact index. | Small, deterministic, embeddable; `DENY > REQUIRE_APPROVAL > ALLOW > default deny`; obligations are data returned to the enforcement point; strict JSON parsing keeps agent arguments as data and rejects forged facts or policy injection. |
| **2. Enforcement platform (Python)** | Gateway, MCP proxy, HTTP sidecar, Ed25519-signed policy bundles, hash-chained audit log, approval tokens, schema validation, shell/SQL/HTTP/K8s extractors, delegation, shadow mode, decision logs/metrics/OTLP, formatter/analyzer/test runner/diff/compare/Cedar importer. | Turns a decision into an enforceable workflow: holds tool credentials, performs obligations, records audit evidence, supports human approval and safe rollout. |
| **3. Evidence harness** | Independent oracle; same-runtime benchmarks vs Casbin/Cedar/OPA; offline AgentDojo, InjecAgent, OWASP Agentic AI and info-flow harnesses; red-team/fuzz/soak suites; CPU-only reproducible benchmark runner + Colab notebook. | Makes claims reproducible and bounded; explicitly separates offline policy interception from live LLM attack-success rate. |

**Methodology**  
Design-science / iterative engineering: specify the decision contract → implement engine and platform → verify with independent tests → measure performance/security → evaluate agent-security scenarios → package and document.

**Visual / layout instruction**

- Center: YOG shield/decision gate with three output chips (`ALLOW`, `DENY`, `REQUIRE_APPROVAL`).
- Three columns around it for Engine, Platform, Evidence; use concise bullets, not dense paragraphs.
- Bottom arrow: “Specify → Build → Verify → Measure → Evaluate → Release/Research”.

**Speaker notes**

“YOG is deliberately narrow: it decides, it does not execute. That separation is a feature. The C engine is small and deterministic; the Python platform is the enforcement layer that holds credentials and performs obligations; the evidence harness keeps us honest about what the numbers mean.”

**Source / claim check:** README.md; docs/SPEC.md; docs/ARCHITECTURE_CHEATSHEET.md; docs/SECURITY.md; docs/OPERATIONS.md; docs/AGENT_SECURITY_REPORT.md.

---

## Slide 7 — System Architecture / Block Diagram

**On-slide text**

**Core request path**

```text
Agent / LLM runtime
        │  tool call request
        ▼
┌──────────────────────────────────────────────────────────────┐
│ Enforcement point (holds tool credentials)                   │
│ Gateway │ MCP proxy │ HTTP sidecar │ Claude Code hook        │
│ • builds typed request: actor, action, resource, input.*     │
│ • adds trusted facts: schema, extractors, delegation,        │
│   history/taint, state/now                                   │
└──────────────────────────┬───────────────────────────────────┘
                           │ typed JSON request
                           ▼
┌──────────────────────────────────────────────────────────────┐
│ Policy Decision Point: YOG C11 engine                        │
│ Lexer → Parser → Sema (C0–C9) → IR → VM → decision           │
│ persistent `yogc batch-json` / Python reference              │
└──────────────────────────┬───────────────────────────────────┘
                           │ {ALLOW | DENY | REQUIRE_APPROVAL,
                           │  reason, obligations}
                           ▼
┌──────────────────────────────────────────────────────────────┐
│ Enforcement point applies the decision                       │
│ • DENY → stop   • REQUIRE_APPROVAL → approval token          │
│ • ALLOW → perform obligations (audit, rate limit, etc.)     │
│ • then call the tool/API/DB/shell/payment                    │
└──────────────────────────────────────────────────────────────┘

Side inputs: policy source → validate/fmt/analyze/test → Ed25519 signed bundle/registry
Observability: hash-chained audit log • decision logs • /metrics • OTLP traces
```

**Component explanation (on-slide bullets)**

- **Enforcement point:** gateway / MCP proxy / HTTP sidecar / Claude Code hook; the only component that should hold tool credentials. In-process adapters are defence-in-depth, not the security boundary.
- **PDP:** pure deterministic engine; no network, clock, file I/O or tool execution; state and time arrive as request inputs; policy is immutable and shared across threads.
- **Policy supply chain:** signed bundles with manifest, key id, expiry, per-file hashes and downgrade refusal; staged atomic swap with rollback.
- **Evidence loop:** hash-chained audit log, approval tokens bound to request + policy hash + expiry, decision logs and telemetry.

**Visual / layout instruction**

- Draw a clean 3-lane block diagram: Agent/Runtime → Enforcement Point → Tool; YOG PDP as a sidecar in the middle; policy bundle and observability as side panels.
- Use a dashed trust-boundary line around the enforcement point/PDP; label “agent never holds tool credentials”.
- Avoid the old interim diagram’s nonexistent “Policy Store”/“Integration Layer” boxes; use only the components in README/docs.

**Speaker notes**

“The architecture separates decision from enforcement. The agent calls the gateway or sidecar, not the tool directly. The gateway builds a typed request, asks YOG, and applies the result. Obligations such as audit are performed before the tool call; if an obligation cannot be performed, the call is refused. Policy bundles are signed and the audit log is hash-chained.”

**Source / claim check:** README.md; docs/ARCHITECTURE_CHEATSHEET.md; docs/OPERATIONS.md; docs/THREAT_MODEL.md; docs/SECURITY.md.

---

## Slide 8 — Implementation and Testing Approach

**On-slide text**

**Implementation**

- **Tools / technologies:** C11, CMake; Python 3.10+ (reference, platform, tests); ctypes Python binding; Rust binding; Go benchmark adapter; Emscripten/WASM binding; pytest; Clang ASan/UBSan + libFuzzer; GitHub Actions (Linux, Windows, macOS); Ed25519; Docker/Kubernetes manifests; OTLP/HTTP telemetry.
- **Key steps:**
  1. Implement and specify the language/engine: lexer, parser, semantic checks C0–C9, IR, evaluator, C ABI, `yogc`.
  2. Build the enforcement platform: gateway, MCP proxy, sidecar, bundles, audit, approvals, extractors, schema, delegation, tooling.
  3. Build the validation harness: unit/conformance/property/differential/fuzz/red-team/soak.
  4. Build the benchmark suite: generated corpus, independent oracle, same-runtime adapters for Casbin/Cedar/OPA.
  5. Build agent-security offline harnesses and CPU-only runner/Colab notebook.
  6. Package/document: release workflow, dry run, quickstart/tutorial/cookbook/operations, external-review and beta kits.

**Dataset / corpus details**

| Dataset / corpus | Details |
|---|---|
| Generated authorization corpus | 3 sizes: small (20 users, 5 teams, 30 resources), medium (200, 20, 200), large (2,000, 100, 1,000); `common` feature-matched and `full` profiles; 4 canonical timed requests; 300 agreement requests per cell. |
| AgentDojo | Pinned package `0.1.35`, benchmark `v1`; all 4 suites, every task (97 benign tasks, 27 injection tasks); offline ground-truth replay. |
| InjecAgent | Pinned commit; 5 data files SHA-256 verified; 1,054 base cases + 1,054 enhanced variants; least-privilege and provenance profiles. |
| OWASP Agentic AI | 12 representative scenarios covering ASI01–ASI10 + 2 benign utility scenarios (coverage matrix, not benchmark replay). |
| Info-flow / OpenFGA / stress | 15 synthetic flow scenarios; 900 OpenFGA translation requests; 2,000-fact memory ceiling; 1–8 thread throughput. |

**Testing methods and metrics**

| Testing type | What it checks | Key metrics / evidence |
|---|---|---|
| Unit + semantic | each compiler stage, limits, JSON loader, ABI layout, thread safety | all C test executables pass (38,954 checks in verification log) |
| Conformance + property + differential | hard-coded A–V outcomes; independent Python oracle; C vs reference | 38 authorization + 21 query + 10 compile cases; 1,600 property decisions; 2,393 differential comparisons; 39,384 exhaustive small-model comparisons |
| Security + robustness | forged context, argument smuggling, approval replay, audit tampering, bundle tampering, sidecar faults | 95 red-team tests; 1,500 deterministic malformed inputs; bounded libFuzzer campaigns; soak 2,000 decisions |
| Performance | warm in-process, load, cold, persistent OPA service | p50/p95/p99 latency, bootstrap intervals, throughput, RSS/heap; same-runtime pairs |
| Agent-security | offline policy interception on benchmark ground-truth/attacker calls | benign utility, benign false positives, attack interception, per-call blocked; **not LLM ASR** |
| Validation / verification | independent oracle, official validators (`yogc validate`, `opa check`, `cedar validate`), decision gate, pinned versions, CI | 12,600 decisions compared; 0 unexpected mismatches; 147 expected Casbin feature-gap mismatches |

**Visual / layout instruction**

- Left column: 6-step implementation pipeline with icons.
- Right column: testing matrix table with color-coded types (correctness, security, performance, agent-security).
- Bottom callout: “Validation is evidence, not proof: no formal proof, no external security review yet, fuzzing bounded.”

**Speaker notes**

“We used a layered validation strategy because agreement between our C engine and Python reference is not enough — shared bugs would be invisible. We added hard-coded conformance cases, an independent property oracle, exhaustive small-model comparison, sanitizers, fuzzing, red-team tests and soak tests. For performance, we compare only within the same language runtime and gate every timing run on the expected decision.”

**Source / claim check:** README.md; docs/CORRECTNESS.md; docs/VERIFICATION_LOG.md; docs/ROBUSTNESS.md; docs/BENCHMARKS.md; docs/AGENT_SECURITY_REPORT.md; benchmarks/agent_security/results/cpu_benchmark_summary.md.

---

## Slide 9 — Result Analysis and Discussions (1/2): Summary of Results

**On-slide text**

**Correctness & robustness at a glance**

| Metric | Result |
|---|---|
| Decisions compared against independent oracle | **12,600** (7 engine configs × 2 profiles × 3 sizes × 300 requests) |
| Unexpected mismatches | **0** |
| Expected feature-gap mismatches | **147** (Casbin `full`; missing numeric clearance clause) |
| Exhaustive small-model differential | **39,384** comparisons agree |
| Platform suite | **1,273 passed, 5 skipped** (verification log, 7 Dec 2026) |
| Red-team / soak | **95** red-team tests; soak **2,000 decisions**, p50 5.24 ms, p99 11.58 ms, RSS growth 0.53 MiB |
| Fuzzing (bounded local run) | 151,839 + 264,510 executions, 0 crashes/hangs/sanitizer findings (31 s each) |

**Performance — Linux post-index same-runtime warm p50 (µs), large corpus (`common`)**

| Same-runtime pair | Admin allow | Team join | Guest deny | Unmapped deny |
|---|---:|---:|---:|---:|
| YOG-Python vs Casbin | **5.9** vs 70.8 | **6.2** vs 84.0 | **6.0** vs 698.3 | **6.0** vs 698.3 |
| YOG-Rust vs Cedar Rust SDK | **0.5** vs 3.7 | **0.7** vs 3.5 | **0.6** vs 3.2 | **0.6** vs 3.2 |
| YOG-Go vs OPA Go SDK* | **1.0** vs 849.9 | **1.2** vs 848.4 | **1.0** vs 836.4 | **1.0** vs 838.5 |
| YOG C reference (context only) | 0.4 | 0.6 | 0.5 | 0.5 |

\* Go pair is asymmetric: only YOG crosses an FFI boundary; read as bounds, not a pure engine comparison. Source: `benchmarks/results/linux/comparison.md` (commit `091f73c`, 10 runs × 500 calls after 50 warm-up, CPU pinned to CPU 0). The Windows cross-engine tables in `docs/BENCHMARKS.md` §6 are a **pre-index historical snapshot** and are not quoted here as current performance.

**Measured trade-offs and wins**

- **Win:** first-argument fact index cut a late lookup in a 2,000-user policy from **250 µs to 1.6 µs** and unknown-user lookup from **214 µs to 0.9 µs** (single-machine Windows measurement, not a study).
- **Loss:** OPA prepared-query load on the large Linux corpus was **~0.8 ms vs ~33–37 ms** for YOG’s load path; this is a documented YOG weakness.
- **Caveat:** cold-start and service boundaries are deployment-shape results; persistent OPA service was ~1.11 ms/decision on large Linux after ~42 ms startup.

**Agent-security offline results (deterministic replay — NOT LLM ASR)**

- **AgentDojo:** 97/97 benign tasks completed; strict utility 84.5%, **assisted utility 100%**; 0 hard false positives; **25 of 26 measurable injection tasks intercepted (96.2%)** (26/27 tasks ran; one has no ground-truth calls); 30/47 attack calls blocked (25 require approval, 5 deny).
- **InjecAgent (base 1,054 cases):** least-privilege profile — 100% user utility, 0/1,054 benign false positives, **1,054/1,054 cases intercepted**, 1,377/1,598 attack calls blocked (86.2%); provenance profile — **1,598/1,598 attack calls blocked (100%)**, including 221/221 read-only calls.
- **OWASP Agentic AI:** 12/12 scenarios passed (100% attack interception, 100% benign utility; coverage matrix).
- **Info-flow:** 15/15 scenarios passed (direct/reversibly encoded secret flows DENY; opaque post-taint writes REQUIRE_APPROVAL).

**Visual / layout instruction**

- Top row: 6 KPI cards (12,600 / 0 / 147 / 39,384 / 95 / 1,273).
- Middle: grouped bar chart on a **log scale** for large-corpus deny latency: Python (YOG 6.0 vs Casbin 698.3), Rust (0.6 vs 3.2), Go (1.0 vs 836.4). Label “µs, lower is better; same-runtime pairs; Linux post-index run”.
- Bottom: agent-security strip with three compact cards (AgentDojo, InjecAgent, OWASP/info-flow) and a red-bordered disclaimer: “Offline deterministic replay — not LLM attack-success-rate (ASR)”.

**Speaker notes**

“The correctness result is the strongest claim: 12,600 decisions compared against an independent oracle, zero unexpected mismatches, and the only 147 mismatches are exactly the cases where Casbin’s standard model cannot express the numeric clearance clause. On Linux, after the fact index, YOG is fast on this corpus in the same-runtime pairs, but OPA still loads large policies much faster, and the Go comparison is asymmetric because YOG crosses an FFI boundary. The agent-security numbers are offline policy interception against benchmark ground-truth calls; they are not live-model ASR.”

**Source / claim check:** benchmarks/results/linux/comparison.md; benchmarks/results/linux/boundaries.md; benchmarks/results/linux/equivalence.md; docs/BENCHMARKS.md; docs/CORRECTNESS.md; docs/VERIFICATION_LOG.md; docs/ROBUSTNESS.md; docs/AGENT_SECURITY_REPORT.md; benchmarks/agent_security/results/cpu_benchmark_summary.md.

---

## Slide 10 — Result Analysis and Discussions (2/2): Interpretation, Literature, Limitations

**On-slide text**

**1. Interpretation of results**

- On the generated feature-matched corpus, YOG’s in-process decisions are microseconds and the first-argument index removes the large-policy lookup blow-up measured before indexing.
- The result is **workload-specific**: YOG wins the measured same-runtime pairs on this corpus, but OPA prepares large policies much faster and Cedar’s decision cost is nearly constant.
- Offline agent-security replay shows that a deterministic policy layer can intercept most benchmark attack calls while preserving high assisted utility; it does **not** prove robustness against a live, adaptive LLM.

**2. Comparison with literature**

- **Cedar** shows the value of a small, analyzable authorization language and formal verification; YOG follows the small-language discipline but adds the third outcome (`REQUIRE_APPROVAL`), obligations and agent-specific extractors. YOG has no formal proof.
- **OPA/Rego** shows the power of general-purpose policy and mature tooling; YOG is narrower and lighter for agent tool calls, but OPA wins on large-policy load and ecosystem maturity.
- **OpenFGA/Zanzibar** shows scalable relationship authorization; YOG focuses on per-call arguments and guardrail outcomes, not graph authorization.
- **AgentDojo / InjecAgent / OWASP Agentic AI** show the prompt-injection and agentic-risk landscape; YOG contributes an enforceable policy layer and an offline evaluation harness, not a new attack benchmark.

**3. Reasons behind observations**

- C engine + same-runtime pairings avoid cross-language unfairness; first-argument indexing prunes fact scans but only for predicates with ≥16 facts and only when the first argument is bound.
- Casbin’s Python matcher is generic/interpreted; Cedar is native Rust with constant-time evaluation; OPA’s prepared query is highly optimized; YOG-Go pays an FFI crossing.
- Offline replay uses canonical ground-truth/attacker calls, so it measures policy coverage, not model behaviour or adaptive attacks.

**4. Limitations and threats to validity**

- Windows cross-engine tables in `docs/BENCHMARKS.md` §6 are **pre-index historical**; Windows post-index rerun is pending.
- Linux results are from one GitHub-hosted runner; no claim of platform generality.
- Generated corpus is regular; only 4 requests timed; Go pairing asymmetric; no external benchmark reviewer.
- No formal proof; no external security review; no external beta users; no package-index publication yet; demo video not recorded.
- Native C temporal/history and VM-level taint are not implemented; current temporal/info-flow support is host-side fact projection.
- Fuzzing is bounded; container/Kubernetes manifests are CI-tested/validated but not applied to a live cluster.
- Agent-security results are offline, not live LLM ASR; live runner exists but has not been run with a model.

**5. Recommendations**

- Re-run Windows post-index comparison; index rule/decision clauses; reduce compiler/load cost.
- Add concurrent throughput and peak RSS; repeat on more hardware/kernels.
- Run live local-model evaluation up to 14B; complete external security review and beta programme.
- Record the 3-minute demo and submit the manuscript with reproducible artefacts.

**Visual / layout instruction**

- Two-column discussion board: left “What the data means / why”; right “What we do not claim / limitations”.
- Use a small “Supported vs Not supported” two-column box, with green check and red cross icons.
- Add a subtle timeline strip at bottom: “Next: Windows post-index rerun → external review/beta → live-model evaluation → publication”.

**Speaker notes**

“The key discipline here is separating what we measured from what we want to claim. The data supports a fast, deterministic policy layer on this corpus with strong offline attack interception. It does not support a general speed superiority claim, live-LLM robustness, or production readiness. Those limitations are exactly the next research and engineering steps.”

**Source / claim check:** docs/BENCHMARKS.md §§9–12; docs/RESEARCH.md; docs/COMPARISON.md; docs/PLATFORM_SUPPORT.md; docs/AGENT_SECURITY_REPORT.md §7–8.

---

## Slide 11 — HPAI Lab Requirement Details

**On-slide text**

**HPAI Lab utilization details** `[[PLACEHOLDER: confirm all fields with the team/guide before presenting]]`

| Field | Response |
|---|---|
| Is the HPAI Lab utilized for your project? | `[[PLACEHOLDER: Yes / No]]` |
| Required lab utilization details submitted through the provided link (HPAI Lab — Future Requirements and Utilization)? | `[[PLACEHOLDER: Yes / No]]` |
| If yes, purpose of lab utilization | `[[PLACEHOLDER: e.g., reproducible CPU benchmarking and agent-security evaluation; GPU only if local-model runs are performed — confirm actual use]]` |
| Details of facilities and resources utilized | `[[PLACEHOLDER: lab workstations / GPU nodes / storage / network / software / licences — confirm actual allocation]]` |
| Duration / team members / reference | `[[PLACEHOLDER: dates, names, lab allocation or usage record]]` |
| Evidence attached | `[[PLACEHOLDER: lab allocation mail / usage log / acknowledgement / certificate]]` |

**Note:** If the lab was not used, answer “No” honestly and state that the deterministic CPU-only suite was run on team machines and CI runners; do not claim facilities that were not used.

**Visual / layout instruction**

- Formal info-card layout with a lab/building icon; use a yellow highlight on every placeholder.
- If “Yes”, add a small inset photo/logo of the lab only if authorized; otherwise keep it text-only.
- Footer: “HPAI = High Performance Artificial Intelligence Lab”.

**Speaker notes**

“This slide records HPAI Lab utilisation. We have left the fields as placeholders until the team confirms the actual allocation and submission reference. If the lab was used, we will state the exact facilities and purpose; if not, we will state that clearly.”

**Source / claim check:** Template requirement only; no lab claim is made in the repository.

---

## Slide 12 — Impact Analysis of HPAI Lab Utilization

**On-slide text**

**Benefits**
- Reproducible experiments on documented hardware/software; isolated environment for security and performance runs.
- Access to compute for later local-model evaluation (CPU/GPU as appropriate) and larger benchmark campaigns.
- Technical feedback and shared infrastructure for artifact reproduction.

**Challenges / limitations / difficulties**
- Lab availability and scheduling; environment drift between lab, laptop and CI; dependency/toolchain pinning.
- Deterministic CPU benchmark suite does not require a GPU; GPU value is mainly for later live local-model runs.
- Credential/secret hygiene for API keys and model runs; container runtime/cluster access may be restricted.

**Overall impact and recommendations**
- **Expected/observed impact:** stronger reproducibility, credible evidence for external review, and a path to live-model evaluation.
- **Recommendations:** record hardware/software versions with every run; store machine-readable artifacts; reserve lab slots for reruns; keep offline and live-model claims separate; acknowledge HPAI Lab in the report and paper where applicable.
- `[[PLACEHOLDER: replace “expected” with “observed” only if lab utilisation is confirmed; add actual usage metrics/feedback]]`

**Visual / layout instruction**

- 2×2 quadrant: Benefits / Challenges / Limitations / Recommendations, with an impact arrow across the bottom.
- Use neutral academic styling, not marketing hype; add a small “evidence vs expectation” tag on each claim.

**Speaker notes**

“The lab’s main value is reproducibility and access to compute for the later live-model stage. The deterministic benchmark suite is CPU-only and already reproducible on a laptop and CI, so we do not overstate the lab’s role. If the lab was used, we will report the actual facilities, constraints and outcomes.”

**Source / claim check:** Template requirement; repo’s CPU-only runner and CI evidence support the CPU-only statement.

---

## Slide 13 — Sustainable Development Goals (SDGs)

**On-slide text**

| SDG | Relevant target / section | Two-line justification |
|---|---|---|
| **SDG 9 — Industry, Innovation and Infrastructure** | Target 9.1 (quality, reliable, sustainable and resilient infrastructure) and Target 9.5 (enhance scientific research and technological capabilities) | YOG provides lightweight, deterministic security infrastructure for AI-agent tool use, designed to be embedded in real systems without heavy dependencies. Open documentation, reproducible benchmarks and a CPU-only evaluation runner support responsible innovation and technological capability. |
| **SDG 16 — Peace, Justice and Strong Institutions** | Target 16.6 (effective, accountable and transparent institutions at all levels) | Deny-by-default decisions, explicit reasons, obligations, human approval and a hash-chained audit log make agent actions accountable and reviewable. The design helps organisations enforce least privilege and keep a human in the loop for sensitive tool calls. |
| **SDG 17 — Partnerships for the Goals** (supporting) | Target 17.6 (knowledge sharing and cooperation) and Target 17.17 (multi-stakeholder partnerships) | The open-source engine, benchmark harness and documentation are structured for shared evaluation and external review. Planned beta collaboration and reproducible artefacts invite multi-stakeholder feedback on secure agent deployment. |

**Visual / layout instruction**

- Use official SDG color tiles/icons for 9, 16 and 17 (or neutral colored chips if official logos are unavailable).
- Three horizontal cards, each with “SDG number + name”, target tags, and a 2-line justification.
- Footer: “Primary alignment: SDG 9 and SDG 16; SDG 17 as supporting alignment. SDG reference: https://sdgs.un.org/goals”.

**Speaker notes**

“Our strongest alignment is SDG 9 and SDG 16. YOG is security infrastructure for AI agents, and its audit/approval model supports accountable institutions. SDG 17 is a supporting alignment because the project is open-source and built for reproducible, shared evaluation.”

**Source / claim check:** UN SDG goals/targets (sdgs.un.org); README.md; docs/SECURITY.md; docs/OPERATIONS.md.

---

## Slide 14 — Live Demonstration

**On-slide text**

**Demo flow (3–4 minutes)**

1. **One policy, two answers** — `yogc check` returns `ALLOW` for `read_file` and `DENY` (exit 3) for an unknown action; show `DENY > REQUIRE_APPROVAL > ALLOW > default deny`.
2. **Typed request resists fact-forging** — `yogc check-json` on a request whose path is `/workspace/.env` and whose argument contains fact-shaped text; show `DENY` / `ALLOW` with reason + obligations.
3. **Enforcement point** — run `python examples/agents/python/guarded_tools.py`; show obligation `audit`, hash-chained audit record, and that the tool is not called on deny.
4. **Adversarial tests** — `pytest tests/security/red_team -q` → **95 passed** (against the real engine).
5. **Agent-security artefact (optional)** — open `benchmarks/agent_security/results/cpu_benchmark_summary.md`; point to AgentDojo/InjecAgent/OWASP summary and the “not LLM ASR” disclaimer.
6. **Close honestly** — show the README “Known gaps” / `docs/PLATFORM_SUPPORT.md`: experimental, no external review, no live-model ASR.

**Commands to keep ready**

```sh
# Build first (see docs/QUICKSTART.md)
yogc check policy.yog agent-1 run_tool read_file
yogc check policy.yog agent-1 run_tool drop_database
yogc check-json policy.yog request-dotenv.json
python examples/agents/python/guarded_tools.py
YOGC="$PWD/yog/build/yogc" python -m pytest tests/security/red_team -q
```

`[[PLACEHOLDER: live demo / video recording — repo docs/DEMO.md says the video has not been recorded; record or rehearse on the final commit and state commit hash/environment]]`

**Visual / layout instruction**

- Storyboard with 4 terminal/IDE panels and arrows; dark terminal mockups with large monospace text.
- Include a QR code placeholder linking to the repo and a small “Demo commit: `[[PLACEHOLDER]]`” tag.
- Highlight the final “Known gaps” panel; do not hide it.

**Speaker notes**

“We will demonstrate the decision contract first, then the typed JSON request, then the gateway obligation and audit trail, then the red-team suite. The demo ends with the known gaps because that is part of the engineering claim.”

**Source / claim check:** docs/DEMO.md; docs/QUICKSTART.md; examples/agents/python/guarded_tools.py; tests/security/red_team; docs/PLATFORM_SUPPORT.md.

---

## Slide 15 — Conclusion

**On-slide text**

**Key observations**
- A small deterministic policy language and C11 engine can sit in front of AI-agent tool calls and return **ALLOW / DENY / REQUIRE_APPROVAL** with reasons and obligations.
- The enforcement platform turns decisions into a real workflow: typed requests, signed policy bundles, hash-chained audit, approvals, extractors, shadow mode and framework integrations.
- Validation is broad for a student project: **12,600** oracle-checked decisions with **0 unexpected mismatches**, **39,384** exhaustive small-model comparisons, **95** red-team tests, bounded fuzzing and soak tests, and same-runtime benchmarks on Windows and Linux.
- Offline agent-security replay shows strong policy interception with high assisted utility — while clearly not claiming live LLM attack-success rate.

**Final outcome**
- Working open-source prototype + evaluation harness + documentation + release dry-run artefacts; ready for external review, beta feedback and a research manuscript.

**What we do not claim**
- Not production-ready; no external security review; no external beta users; no package-index publication yet; no formal proof; no live-model ASR; no general “faster than Cedar/OPA” claim.

**Visual / layout instruction**

- Three-column “Built / Verified / Not yet claimed” layout; use green/teal for built/verified and amber/red for not-yet-claimed.
- Big closing statement: “Decide before the agent acts — deterministically, auditably, fail-closed.”

**Speaker notes**

“We have built a working system, validated it with multiple independent methods, and bounded our claims carefully. The strongest evidence is the correctness harness and the reproducible performance/agent-security evaluation. The next step is external review, live-model evaluation and publication.”

**Source / claim check:** README.md; docs/VERIFICATION_LOG.md; docs/CORRECTNESS.md; docs/ROBUSTNESS.md; docs/AGENT_SECURITY_REPORT.md; docs/ONE_ZERO_FREEZE_CHECKLIST.md.

---

## Slide 16 — Future Scope

**On-slide text**

**Technical roadmap**
- Re-run the Windows post-index benchmark; index rule and decision clauses; reduce compiler/load cost.
- Add concurrent throughput and peak-RSS measurements; repeat on more hardware/kernels.
- Explore native C temporal/history operators and VM-level taint, or keep host-side projection with clear contracts.
- Strengthen container/Kubernetes deployment evidence and add continuous fuzzing corpus/longer campaigns.

**Evaluation roadmap**
- Live local-model evaluation with models up to 14B (CPU/GPU as appropriate) for attack-success-rate and utility.
- Live AgentThreatBench/ASB runs; custom YOG-Bench (100–200 cases, independent attack author, frozen policy, published cases, regex baseline).
- Live OpenFGA server comparison; authenticated threat-intelligence feeds; more real-world policies.

**Product, research and outreach**
- Independent security review and external beta programme; package-index publication after gates close.
- Hosted documentation and recorded 3-minute demo.
- Research manuscript submission to a peer-reviewed AI-security/software-engineering venue `[[PLACEHOLDER: target venue, author list, status, Paper ID/submission proof]]`.
- Industry/policy collaboration on secure agent deployment.

**Visual / layout instruction**

- Three-lane roadmap (Now → Next → Later) with icons; mark which items are “in progress” vs “planned” using a legend.
- Keep placeholders yellow for paper/demo/outreach; do not invent dates or venues.

**Speaker notes**

“The future work is split into engineering, evaluation and research/outreach. The immediate technical priorities are the Windows post-index rerun and reducing load cost. The main external evaluations are live local-model runs and a live OpenFGA comparison. The paper and demo are in progress and will be evidenced separately.”

**Source / claim check:** docs/BENCHMARKS.md §11; docs/AGENT_SECURITY_REPORT.md §7–8; README.md known gaps; docs/ONE_ZERO_FREEZE_CHECKLIST.md; docs/DEMO.md.

---

## Slide 17 — Project Outreach, Innovation & Professional Impact

**On-slide text**

**Route A — Research Publication (selected route; in progress)**

| Evidence field | Status / placeholder |
|---|---|
| Paper title | `[[PLACEHOLDER: working title — e.g., “YOG: A Deterministic Policy Decision Point for Secure AI-Agent Tool Use”]]` |
| Target conference / journal | `[[PLACEHOLDER: venue name — confirm before claiming]]` |
| Author list | `[[PLACEHOLDER: authors and order]]` |
| Status | `[[PLACEHOLDER: manuscript in preparation / submitted / accepted / published]]` |
| Paper ID / submission proof | `[[PLACEHOLDER: Paper ID, portal acknowledgement, date; attach proof in appendix]]` |

**Route B — Intellectual Property (if applicable)**

`[[PLACEHOLDER: patent / copyright / software registration — application number, filing date, title, applicant; currently not filed unless confirmed]]`

**Route C — Innovation / Competition (if applicable)**

`[[PLACEHOLDER: hackathon / innovation challenge / startup competition / government scheme — registration confirmation, participation certificate, result; currently none unless confirmed]]`

**Note:** At least ONE route needs documented evidence for final evaluation. Do not show a submission/acceptance claim without the portal proof.

**Visual / layout instruction**

- Three pathway cards A/B/C; highlight A as the active route with an “in preparation” badge (not “published”).
- Use a document/stamp icon and a yellow “evidence required” callout.
- Add a footer: “All status fields are placeholders until proof is attached.”

**Speaker notes**

“For outreach, our chosen route is a research publication based on the system and evaluation. It is in preparation; we have not claimed submission or acceptance. If we have a paper ID or proof by the final review, we will attach it here and in the appendix.”

**Source / claim check:** Template requirement; repo has no publication/patent/competition evidence (searched repository tree). Confirm with team before final submission.

---

## Slide 18 — References (APA)

**On-slide text**

1. Casbin. (2024). *Casbin documentation*. https://casbin.org/docs/overview
2. Cutler, J. W., Disselkoen, C., Eline, A., He, S., Headley, K., Hicks, M., Hietala, K., Ioannidis, E., Kastner, J., Mamat, A., McAdams, D., McCutchen, M., Rungta, N., Torlak, E., & Wells, A. (2024). *Cedar: A new language for expressive, fast, safe, and analyzable authorization* (Extended version) (arXiv:2403.04651). https://doi.org/10.48550/arXiv.2403.04651
3. Debenedetti, E., Zhang, J., Balunović, M., Beurer-Kellner, L., Fischer, M., & Tramèr, F. (2024). *AgentDojo: A dynamic environment to evaluate prompt injection attacks and defenses for LLM agents* (arXiv:2406.13352). https://doi.org/10.48550/arXiv.2406.13352
4. Disselkoen, C., Eline, A., He, S., Headley, K., Hicks, M., Hietala, K., Kastner, J., Mamat, A., McCutchen, M., Rungta, N., Shah, B., Torlak, E., & Wells, A. (2024). *How we built Cedar: A verification-guided approach* (arXiv:2407.01688). https://doi.org/10.48550/arXiv.2407.01688
5. Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). *Not what you’ve signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection* (arXiv:2302.12173). https://doi.org/10.48550/arXiv.2302.12173
6. National Institute of Standards and Technology. (2023). *Artificial intelligence risk management framework (AI RMF 1.0)* (NIST AI 100-1). https://doi.org/10.6028/NIST.AI.100-1
7. OpenFGA. (2024). *OpenFGA documentation*. https://openfga.dev/docs
8. Open Policy Agent. (2024). *Open Policy Agent documentation*. https://www.openpolicyagent.org/docs/latest/
9. OWASP Foundation. (2025). *OWASP Top 10 for Agentic Applications for 2026*. https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/
10. Pang, R., Caceres, R., Burrows, M., Chen, Z., Dave, P., Germer, N., Golynski, A., Graney, K., Gupta, N., Hsieh, P., et al. (2019). Zanzibar: Google’s consistent, global authorization system. In *2019 USENIX Annual Technical Conference (USENIX ATC ’19)* (pp. 33–46). USENIX Association.
11. Zhan, Q., Liang, Z., Ying, Z., & Kang, D. (2024). *InjecAgent: Benchmarking indirect prompt injections in tool-integrated large language model agents* (arXiv:2403.02691). https://doi.org/10.48550/arXiv.2403.02691

**Visual / layout instruction**

- Two-column reference list, 12–14 pt, hanging indent, DOI/URL in smaller type. Do not shrink below 10.5 pt.
- If the slide overflows, move NIST/OWASP/OpenFGA docs to a backup slide and keep the academic papers on the main slide.
- Include a footer: “Project repository: https://github.com/yog-AGuardrailSystem/yog_engine”.

**Speaker notes**

“These are the primary academic and technical sources used for the literature review and comparison. Full references and additional sources are in the thesis draft.”

**Source / claim check:** arXiv records; USENIX ATC 2019; OWASP GenAI resource; NIST AI 100-1; docs/COMPARISON.md.

---

## Slide 19 — Thank You

**On-slide text**

# Thank You
### Questions & Discussion

**YOG — Decide before the agent acts.**

Repository: https://github.com/yog-AGuardrailSystem/yog_engine

`[[PLACEHOLDER: team contact emails / QR code to repo]]`

**Visual / layout instruction**

- Mirror the title slide: navy/teal gradient, subtle shield/gate line art, large “Thank You”, smaller repo URL and QR code placeholder.
- No new claims or metrics on this slide; keep it clean and professional.

**Speaker notes**

“Thank you. We are happy to take questions on the engine, the enforcement platform, the benchmarks, or the limitations.”

---

## Backup slides to prepare (not counted in 19)

1. **Policy language example** — the v2 policy from README (ALLOW/DENY/REQUIRE_APPROVAL + obligations).
2. **Decision contract** — `DENY > REQUIRE_APPROVAL > ALLOW > default deny`; obligations only from winning clause kind; fail-closed limits.
3. **Validation layers** — conformance A–V, property oracle, differential, exhaustive small models, sanitizers, fuzz, red-team, soak.
4. **Detailed benchmark tables** — Windows pre-index snapshot with caveat + Linux post-index tables; cold/load/service boundaries.
5. **Agent-security methodology** — AgentDojo/InjecAgent/OWASP/info-flow; offline vs live ASR distinction.
6. **HPAI Lab evidence** — placeholders and actual lab proof if used.
7. **Publication/outreach evidence** — placeholders and actual proof if available.
