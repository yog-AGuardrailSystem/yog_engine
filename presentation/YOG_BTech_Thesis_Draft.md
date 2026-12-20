# YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use

**B.Tech Project Thesis Draft**  
**Department of Computer Science and Engineering**  
**Faculty of Engineering and Technology**  
**M. S. Ramaiah University of Applied Sciences, Bengaluru – 560 054**  
**December 2026**

> **Draft status:** This is a thesis draft following the structure of `B.Tech Project Template.docx`. Fields in `[[PLACEHOLDER: ...]]` must be completed by the team. All technical claims are grounded in the repository at `https://github.com/yog-AGuardrailSystem/yog_engine` (main `d671adb`, plus the CPU-only agent-security branch `553cd87`). Do not turn placeholders into claims without documentary evidence.

---

## Title Page

**YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use**

B.Tech Project Work  
in  
Department of Computer Science and Engineering

Submitted By

| Sl. No. | Name | Reg. No. |
|---|---|---|
| 1 | `[[PLACEHOLDER: Student 1]]` | `[[PLACEHOLDER]]` |
| 2 | `[[PLACEHOLDER: Student 2]]` | `[[PLACEHOLDER]]` |
| 3 | `[[PLACEHOLDER: Student 3]]` | `[[PLACEHOLDER]]` |
| 4 | `[[PLACEHOLDER: Student 4]]` | `[[PLACEHOLDER]]` |

Supervisor: `[[PLACEHOLDER: Supervisor 1]]`  
`[[PLACEHOLDER: Supervisor 2, if applicable]]`

December 2026

Faculty of Engineering and Technology  
M. S. Ramaiah University of Applied Sciences  
Bengaluru – 560 054

---

## Declaration

I/We hereby declare that the project work entitled **“YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use”** is a record of original work carried out by the team under the supervision of `[[PLACEHOLDER: Supervisor name(s)]]`, in partial fulfilment of the academic requirements for the award of the B.Tech degree of M. S. Ramaiah University of Applied Sciences, Bengaluru. The work has not been submitted, either in part or in full, to any other university or institution for the award of any degree or diploma. All sources of information and prior work have been acknowledged through citations and references.

| Sl. No. | Reg. No. | Student Name | Signature |
|---|---|---|---|
| 1 | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` |
| 2 | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` |
| 3 | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` |
| 4 | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` | `[[PLACEHOLDER]]` |

Date: `[[PLACEHOLDER: XX December 2026]]`

---

## Acknowledgements

We take this opportunity to express our sincere gratitude to M. S. Ramaiah University of Applied Sciences, Bengaluru, for providing an opportunity to carry out this project and for the academic environment that supported it. We are deeply grateful to our supervisor(s), `[[PLACEHOLDER: Supervisor name(s) and designation]]`, for their guidance, technical feedback and encouragement throughout the project. We thank the Head of the Department of Computer Science and Engineering, the Dean of the Faculty of Engineering and Technology, and the university leadership for their support and for providing the facilities and resources required for the work. We also acknowledge the open-source community and the authors of the benchmarks, policy engines and tools used in our evaluation. Finally, we thank our families, friends and well-wishers for their patience and support throughout this endeavour.

---

## Abstract

This project designs and evaluates YOG, a deterministic policy decision point for AI agents that invoke external tools. Modern agents can execute shell commands, modify databases, call APIs and initiate payments, yet many deployments lack a lightweight, auditable gate that decides before each action. The work is motivated by indirect prompt-injection risks and the need for least-privilege, human-in-the-loop control over agent tool use.

The system combines a C11 policy language and decision engine with a Python enforcement platform. The engine supports ALLOW, DENY and REQUIRE_APPROVAL with reasons and obligations, deny-override, default deny and fail-closed resource limits. The platform adds a gateway, MCP proxy, HTTP sidecar, signed policy bundles, hash-chained audit logging, approval tokens, extractors and agent-framework integrations. Validation uses an independent oracle, conformance, property, differential, fuzz, red-team and soak tests, plus same-runtime benchmarks against Casbin, Cedar and OPA.

Results show 12,600 oracle-checked decisions with zero unexpected mismatches, 39,384 exhaustive small-model comparisons, 95 passing red-team tests and bounded fuzzing/soak evidence. On the Linux post-index corpus, YOG was faster than Casbin, Cedar and OPA in the measured same-runtime warm pairs, while OPA retained a large-policy load advantage. Offline AgentDojo, InjecAgent, OWASP Agentic AI and information-flow evaluations demonstrate policy interception with high assisted utility. These results are bounded: no live-model attack-success-rate claim, formal proof or external security review is made.

**Keywords:** AI-agent security, policy decision point, authorization, prompt injection, guardrails, C11, deterministic evaluation, fail-closed systems.

---

## Table of Contents

`[[PLACEHOLDER: Generate/update the Table of Contents in Word after final pagination. Suggested structure below.]]`

- Certificate
- Declaration
- Acknowledgements
- Abstract
- Table of Contents
- List of Tables
- List of Figures
- Nomenclature / Abbreviations and Acronyms
- Chapter 1: Introduction
- Chapter 2: Literature Review and Problem Formulation
- Chapter 3: Problem Statement
- Chapter 4: System Design, Implementation and Validation
- Chapter 5: Results and Discussions
- Chapter 6: Conclusions and Future Scope
- Project Outreach, Innovation and Professional Impact
- References
- Appendices

---

## List of Tables

- Table 2.1: Summary of reviewed literature and research gaps
- Table 3.1: Objectives, methods and resources
- Table 4.1: Mapping of system components to implementation artefacts
- Table 4.2: Validation and testing matrix
- Table 4.3: HPAI Lab utilisation details (placeholders)
- Table 5.1: Correctness and verification results
- Table 5.2: Linux post-index same-runtime warm latency (large corpus, µs)
- Table 5.3: Load, cold-start and service boundary results
- Table 5.4: AgentDojo offline policy interception results
- Table 5.5: InjecAgent offline least-privilege and provenance results
- Table 5.6: Realisation of objectives
- Table 6.1: SDG alignment summary

`[[PLACEHOLDER: Update page numbers after final formatting.]]`

---

## List of Figures

- Figure 1.1: Tool-using AI agent risk context and the need for a decision gate
- Figure 2.1: Evolution of authorization models toward agent-facing policy decision points
- Figure 4.1: YOG system architecture and trust boundaries
- Figure 4.2: Policy compilation and evaluation pipeline
- Figure 4.3: Enforcement workflow with obligations, approval and audit
- Figure 5.1: Large-corpus warm decision latency (log scale, same-runtime pairs)
- Figure 5.2: First-argument index before/after lookup latency
- Figure 5.3: Agent-security offline utility and attack-interception summary
- Figure 6.1: Roadmap from current prototype to external review and live-model evaluation

`[[PLACEHOLDER: Insert generated diagrams/charts and update page numbers.]]`

---

## Abbreviations and Acronyms

| Abbreviation | Expansion |
|---|---|
| ABAC | Attribute-Based Access Control |
| ABI | Application Binary Interface |
| API | Application Programming Interface |
| ASR | Attack Success Rate |
| CI | Continuous Integration |
| CLI | Command-Line Interface |
| DLP | Data Loss Prevention |
| FFI | Foreign Function Interface |
| HPAI | High Performance Artificial Intelligence (Lab) |
| IR | Intermediate Representation |
| JSON | JavaScript Object Notation |
| LLM | Large Language Model |
| MCP | Model Context Protocol |
| OPA | Open Policy Agent |
| OTLP | OpenTelemetry Protocol |
| PDP | Policy Decision Point |
| PEP | Policy Enforcement Point |
| RBAC | Role-Based Access Control |
| ReBAC | Relationship-Based Access Control |
| RSS | Resident Set Size |
| SDK | Software Development Kit |
| TOCTOU | Time-of-Check to Time-of-Use |
| VM | Virtual Machine (evaluator) |
| WASM | WebAssembly |

---

# Chapter 1: Introduction

## 1.1 Background and Motivation

Large language model (LLM) agents are increasingly used to plan and execute actions through external tools: shell commands, databases, web APIs, email, calendars, cloud infrastructure and payment systems. Tool use — where the model interleaves reasoning with calls to external tools — is a core capability of modern agent architectures (Yao et al., 2023). Tool use turns an agent from a text generator into an actor that can change the state of real systems. This capability creates a security problem: the agent’s decision to call a tool must be authorised before the call happens, with an auditable reason, and with the ability to stop and ask a human when the action is sensitive.

Indirect prompt injection is a documented attack class in which untrusted content retrieved or processed by an LLM-integrated application manipulates the agent into performing unintended actions (Greshake et al., 2023). Benchmarks such as AgentDojo and InjecAgent show that tool-integrated agents remain vulnerable to such attacks (Debenedetti et al., 2024; Zhan et al., 2024). The OWASP Top 10 for Agentic Applications for 2026 similarly identifies goal hijacking, tool misuse, privilege abuse, supply-chain risks and unexpected code execution as major agentic risks (OWASP Foundation, 2025). These risks motivate an enforcement layer that does not rely on the model’s judgement alone.

Existing authorization engines such as Cedar, Open Policy Agent (OPA)/Rego, OpenFGA and Casbin provide powerful general-purpose policy evaluation (Cutler et al., 2024; Open Policy Agent, 2024; OpenFGA, 2024; Casbin, 2024). However, an agent guardrail has specific requirements: a three-way outcome (`ALLOW`, `DENY`, `REQUIRE_APPROVAL`), obligations that the enforcement point must perform, strict separation between agent-controlled input and trusted facts, deterministic replayability, fail-closed behaviour under resource limits, and practical integrations with agent runtimes. This project investigates whether a small, focused policy decision point can satisfy those requirements while remaining fast and auditable.

## 1.2 Research Issues and Significance

The project explores four research issues:

1. **Decision semantics for agent tool calls.** How can a policy language express allow, deny, human approval and obligations with deterministic precedence and fail-closed defaults?
2. **Enforcement beyond the decision.** How can the decision point be connected to an enforcement point that holds tool credentials, performs obligations, records an audit trail and handles approvals without letting the agent forge facts?
3. **Evidence of correctness and performance.** How can we validate the engine against independent oracles, not just a second implementation, and measure performance fairly across language runtimes?
4. **Agent-security usefulness.** How can we evaluate policy interception against established agent-security benchmarks while being explicit that offline replay is not a live-model attack-success-rate measurement?

The significance of the work is threefold. First, it provides a concrete, open-source prototype of a fail-closed policy decision point for agent tool use. Second, it contributes a reproducible evaluation harness that separates correctness, robustness, performance and offline agent-security evidence. Third, it documents the limits of the evidence so that future research and deployment can build on it without overclaiming.

## 1.3 Brief Preview of the Report

Chapter 2 reviews authorization models, policy engines and agent-security benchmarks, and formulates the research gaps. Chapter 3 states the problem, aim, objectives, scope and methodology. Chapter 4 describes the proposed system, its architecture, implementation, testing approach and HPAI Lab details. Chapter 5 presents correctness, performance, robustness and agent-security results with interpretation and limitations. Chapter 6 concludes the work and outlines future scope. The outreach and innovation status, references and appendices follow.

---

# Chapter 2: Literature Review and Problem Formulation

## 2.1 Background Theory

Authorization answers the question: *may this principal perform this action on this resource under these conditions?* Classical models include role-based access control (RBAC), attribute-based access control (ABAC) and relationship-based access control (ReBAC). Policy engines externalise authorization logic from application code so that policies can be written, reviewed and changed independently.

For AI-agent tool calls, the authorization question becomes richer. The principal is an agent acting for a user; the action is a tool invocation with arguments; the resource may be a file path, SQL statement, URL, Kubernetes object or payment target; and the context may include user intent, delegation chain, data provenance, history and time. The decision may be boolean, but practical agent guardrails often need a third outcome: “ask a human”. They also need obligations such as writing an audit record, rate limiting or truncating output. The decision must be cheap enough to sit in an agent loop and deterministic enough to replay for incident analysis.

Two design principles from the project are important. First, **the engine decides; the enforcement point enforces**. In-process guards can be bypassed by agent code, so the agent should not hold credentials for protected tools; it must reach them through a gateway or sidecar that holds credentials and consults the decision point. Second, **unknown or failed evaluation must not become ALLOW**. The decision contract is `DENY > REQUIRE_APPROVAL > ALLOW > default deny`, and evaluation errors, type errors, limit violations or malformed requests are treated as deny by the caller.

## 2.2 Critical Review of Literature

The review is organised from foundational authorization systems to recent agent-security benchmarks. Table 2.1 summarises the papers and technical documents most relevant to the problem formulation.

**Table 2.1: Summary of reviewed literature and research gaps**

| Paper / source (oldest to latest) | Approach | Result analysis | Gap / challenge relevant to this project |
|---|---|---|---|
| Pang et al. (2019), *Zanzibar: Google’s Consistent, Global Authorization System*, USENIX ATC | Relationship-based authorization over a global tuple graph with consistency guarantees. | Demonstrated scalable, consistent authorization for Google-scale applications; inspired OpenFGA and ReBAC systems. | Relationship queries do not directly express per-tool-call argument checks, deny-override, approval outcomes or obligations; not designed as an agent guardrail. |
| Greshake et al. (2023), *Not what you’ve signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection* | Taxonomy and demonstration of indirect prompt injection against LLM-integrated applications. | Showed that retrieved content can hijack tool/API calls and that mitigations were lacking. | Establishes the attack motivation but does not provide an enforceable policy decision layer. |
| Cutler et al. (2024), *Cedar: A New Language for Expressive, Fast, Safe, and Analyzable Authorization* | Rust authorization language with a Lean-modelled core, SMT-based analysis and default-deny `forbid`/`permit` semantics. | Fast, analyzable, formally modelled; strong policy analysis and readability. | No built-in `REQUIRE_APPROVAL` outcome or obligations; not agent-tool-specific; no extractors/approval workflow. YOG has no formal proof and does not claim Cedar’s assurance. |
| Disselkoen et al. (2024), *How We Built Cedar: A Verification-Guided Approach* | Verification-guided development: executable model, Lean proofs, differential random testing and property-based testing. | Found and fixed bugs in Cedar’s validator and implementation; demonstrates the value of layered verification. | Shows the assurance gap in student/prototype projects; YOG uses tests and differential checks, not a machine-checked proof. |
| Zhan et al. (2024), *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents* | Benchmark of 1,054 base cases plus enhanced variants covering user tools and attacker tools. | Showed high vulnerability of tool-integrated LLM agents to indirect prompt injection. | Benchmark supplies tool names, not attacker arguments; evaluates agents, not policy engines; offline replay cannot substitute for live ASR. |
| Debenedetti et al. (2024), *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents* | Extensible environment with 97 realistic benign tasks and 629 security cases across four suites. | Exposes challenges for attacks and defenses; widely used to evaluate agent robustness. | Not a policy engine or enforcement layer; live evaluation requires model runs and budget; offline ground-truth replay measures policy coverage only. |
| Open Policy Agent (2024), *Open Policy Agent documentation* | General-purpose declarative policy engine (Rego) over JSON; library, CLI and server deployment modes. | Mature CNCF-graduated ecosystem; highly flexible and widely deployed. | No built-in third outcome or obligations; general-purpose complexity; OPA’s prepared-query load is faster than YOG’s on large policies in our measurements. |
| OpenFGA (2024), *OpenFGA documentation* | Open-source ReBAC authorization system inspired by Zanzibar; relationship tuples and authorization models. | Scalable relationship authorization with multiple SDKs and storage backends. | Not aimed at per-call tool arguments, approval outcomes or obligations; our evaluation uses a local evaluator, not a live server. |
| Casbin (2024), *Casbin documentation* | Model-and-policy-file authorization library supporting RBAC/ABAC-style enforcement. | Simple and widely used; easy to embed in applications. | Standard model cannot express numeric clearance comparisons without custom functions; in our `full` corpus this produced 147/900 expected mismatches; no approval/obligations/agent specifics. |
| OWASP Foundation (2025), *OWASP Top 10 for Agentic Applications for 2026* | Peer-reviewed risk taxonomy for autonomous and agentic AI systems (ASI01–ASI10). | Consolidates agentic risks such as goal hijack, tool misuse, privilege abuse and supply-chain attacks. | A taxonomy, not an enforcement engine; useful to structure policy coverage scenarios but not a benchmark of policy performance. |
| National Institute of Standards and Technology (2023), *AI Risk Management Framework (AI RMF 1.0)* | Voluntary risk-management framework for trustworthy AI: govern, map, measure and manage. | Provides a common vocabulary for AI risk governance and accountability. | High-level guidance; does not provide a concrete policy language or runtime guardrail. |

### 2.2.1 Critical observations

The literature shows a clear separation between **authorization engines** and **agent-security benchmarks**. Cedar, OPA, OpenFGA and Casbin provide strong authorization foundations, but they were not designed around the three-way agent decision (`ALLOW`/`DENY`/`REQUIRE_APPROVAL`), obligations, tool-argument extraction and human approval. Cedar’s formal assurance is substantially stronger than what a prototype can claim; OPA’s ecosystem and general-purpose flexibility are much broader; OpenFGA’s relationship model is better suited to graph authorization; Casbin is simpler but less expressive for numeric conditions.

Conversely, AgentDojo, InjecAgent and OWASP Agentic AI describe the threat landscape and evaluation scenarios, but they do not supply an enforcement engine. A practical agent guardrail must connect the two worlds: a deterministic policy decision point that can be evaluated against agent-security scenarios and embedded in a real enforcement path. The gap is therefore not “another general policy language”; it is a **small, fail-closed, agent-facing decision point with a clear enforcement contract and honest, reproducible evidence**.

### 2.2.2 Assumptions and scope of the review

The review assumes that an agent runtime can be modified or wrapped so that tool calls pass through an enforcement point. It assumes that policy authors can express rules over trusted facts supplied by the host (identity, role, resource attributes, extracted command/SQL/URL/Kubernetes facts) and over per-request input. It does not assume that the policy engine can inspect model internals or reliably classify intent from natural language. It also does not assume that offline benchmark replay equals live-model robustness.

## 2.3 Problem Formulation

### 2.3.1 Research gaps

1. **Agent-specific decision contract:** existing engines provide boolean or structured decisions, but lack a built-in third outcome and obligations tied to the winning clause.
2. **Enforcement gap:** a decision is not enough; the system needs a gateway/sidecar that holds credentials, performs obligations, records audit evidence and handles approvals.
3. **Request integrity:** agent-controlled arguments must not be able to forge trusted facts or inject policy text.
4. **Evidence gap:** performance comparisons often mix language runtimes and boundaries, and agent-security claims are sometimes conflated with live LLM attack-success rate.
5. **Deployment and assurance gap:** prototypes often lack signed policy bundles, fail-closed behaviour, robustness campaigns and explicit limitations.

### 2.3.2 Research questions

- **RQ1 (performance):** What are the latency, load, cold-start and service costs of a YOG decision, and how do they scale with policy size?
- **RQ2 (expressiveness):** Which authorization and guardrail patterns can YOG express directly, and where do translations to Cedar, OPA/Rego and Casbin lose fidelity?
- **RQ3 (security and reliability):** Does the implementation fail closed and remain isolated under adversarial policies, forged requests, approval replay, audit tampering and concurrent requests?
- **RQ4 (agent-security usefulness):** How well does a deterministic policy layer intercept benchmark attack calls while preserving benign utility, and what does that evidence *not* establish?

---

# Chapter 3: Problem Statement

## 3.1 Title of the Dissertation

**YOG: A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use**

## 3.2 Aim

To design, implement and evaluate a small, deterministic and fail-closed policy decision point for AI-agent tool calls, together with an enforcement platform and a reproducible validation harness, so that agent actions can be authorised with explicit reasons, obligations, human approval and audit evidence.

## 3.3 Objectives

**Table 3.1: Objectives, methods and resources**

| Objective No. | Statement of the objective | Method / methodology | Resources utilised |
|---|---|---|---|
| 1 | Design and implement a deterministic policy language and C11 decision engine supporting `ALLOW`, `DENY`, `REQUIRE_APPROVAL`, obligations, deny-override, default deny and fail-closed limits. | Language specification; compiler pipeline (lexer, parser, semantic checks C0–C9, IR, VM); C API/CLI; typed JSON request loader; unit/conformance/property/differential tests. | C11, CMake, MSVC/Clang, Python reference interpreter, GitHub Actions. |
| 2 | Build an enforcement platform that turns decisions into an enforceable workflow with signed policy bundles, audit logging, approvals, extractors and agent-framework integrations. | Gateway, MCP proxy, HTTP sidecar, Ed25519 bundles, hash-chained audit log, approval tokens, schema/delegation, extractors, tooling; integration tests. | Python 3.10+, pytest, real `yogc`, Docker/Kubernetes manifests, LangChain/OpenAI Agents/Claude hook contracts. |
| 3 | Validate correctness, security and performance using independent oracles, robustness campaigns and same-runtime benchmarks against Casbin, Cedar and OPA. | Conformance A–V, property oracle, differential/exhaustive tests, ASan/UBSan, fuzzing, red-team, soak; generated corpus; same-runtime pairings; decision gates. | Windows 11 laptop, Linux GitHub-hosted runner, Casbin 1.43.0, Cedar 4.14.1, OPA 1.22.4, Clang/libFuzzer. |
| 4 | Evaluate agent-security usefulness on offline benchmarks and prepare reproducible artefacts, documentation and a research/outreach pathway. | Offline AgentDojo/InjecAgent/OWASP Agentic AI/info-flow harnesses; CPU-only runner and Colab notebook; documentation and manuscript plan. | AgentDojo 0.1.35, pinned InjecAgent data, Python, Colab CPU runtime, repo docs. |

## 3.4 Scope of Present Investigation

**In scope:** a C11 policy language and engine for v2 policies; deterministic decision semantics and obligations; typed JSON requests; fail-closed limits; a Python enforcement platform; signed bundles, audit log and approvals; shell/SQL/HTTP/Kubernetes extractors; integrations with Claude Code, LangChain, OpenAI Agents SDK, Claude Agent SDK, Rust and WASM; correctness/security/performance validation; offline agent-security evaluation; documentation and release dry-run artefacts.

**Out of scope / not claimed:** formal proof of the decision core; live LLM attack-success-rate measurement; native C temporal/history operators and VM-level taint (currently host-side fact projection); a live OpenFGA server comparison; production deployment at scale; external security review or beta sign-off; package-index publication; legal review; GPU-scale/large-cluster study.

## 3.5 Methods and Methodology to Attain Each Objective

The project follows a design-science and empirical-software-engineering methodology. Objective 1 is addressed by specifying the decision contract before implementation and validating it with hard-coded conformance cases, a property oracle that does not use the YOG solver, and an exhaustive small-model differential. Objective 2 is addressed by building the enforcement point around the engine and testing it against the real `yogc` process, including red-team attacks. Objective 3 uses a generated corpus with an independent oracle, same-runtime pairing, pinned versions, decision gates and boundary separation (warm, load, cold, service). Objective 4 uses pinned offline benchmarks, explicit separation of offline interception from live ASR, and a CPU-only reproducible runner.

## 3.6 Expected Contributions and Deliverables

- A working open-source policy language, C11 engine and enforcement platform.
- A validation harness covering correctness, robustness and performance.
- Offline agent-security evaluation artefacts and a CPU-only reproducibility path.
- Documentation for quickstart, operations, threat model, benchmarks and known gaps.
- A research manuscript in preparation and a live demonstration `[[PLACEHOLDER: paper title/venue/status, demo recording/commit]]`.

---

# Chapter 4: System Design, Implementation and Validation

*(Template note: the CSE chapter title for a cybersecurity/software-engineering project may be “Security Framework Design and Implementation” or “System Design, Implementation and Validation”. This draft uses the latter.)*

## 4.1 Proposed System Overview

YOG is a policy decision point (PDP) for AI-agent tool calls. The agent or agent runtime asks YOG before invoking a tool; YOG returns one of three decisions — `ALLOW`, `DENY` or `REQUIRE_APPROVAL` — together with a reason and zero or more obligations. YOG never executes tools, reads files, accesses the network or reads the clock during evaluation. State and time are supplied as request inputs, so the same policy, state version and inputs produce the same decision.

The system has three layers:

1. **Decision engine (C11):** lexer, parser, semantic analysis (compile rules C0–C9), clause-table intermediate representation, evaluator/VM, public C ABI and `yogc` CLI.
2. **Enforcement platform (Python):** gateway, MCP proxy, HTTP sidecar, signed policy bundles, hash-chained audit log, approvals, schema, delegation, extractors, shadow mode, decision logs and telemetry, plus developer tooling.
3. **Validation and evaluation harness:** C/Python tests, conformance/property/differential/fuzz/red-team/soak suites, benchmark corpus/adapters, and offline agent-security harnesses.

## 4.2 System Architecture and Component Design

**Figure 4.1: YOG system architecture and trust boundaries** `[[PLACEHOLDER: insert clean block diagram from PPT slide 7 / draw in draw.io or PowerPoint]]`

The architecture separates the **policy enforcement point (PEP)** from the **policy decision point (PDP)**. The agent calls the enforcement point, not the protected tool directly. The enforcement point holds tool credentials, builds a typed request containing actor, action, resource, `input.*` values, trusted context, state and time, and asks the PDP. The PDP returns a decision, reason and obligations. The enforcement point applies the decision: on `DENY` it stops; on `REQUIRE_APPROVAL` it requests an approval token; on `ALLOW` it performs the obligations (for example, write an audit record, apply a rate limit or truncate output) and then invokes the tool. If an obligation cannot be performed, the call is refused.

**Component roles**

| Component | Role | Key design point |
|---|---|---|
| C11 engine (`yog/`) | Compiles and evaluates `.yog` policies; exposes C ABI and `yogc`. | Deterministic, no I/O, no recursion; bounded steps/depth/solutions/time/memory; immutable compiled module shared across threads. |
| Policy language | Declarative facts, rules, allow/deny/require_approval clauses, built-ins and obligations. | `DENY > REQUIRE_APPROVAL > ALLOW > default deny`; strict JSON requests keep agent values as data, not policy text. |
| Gateway (`yog_platform/gateway.py`) | Enforcement point for tool calls; builds trusted requests; performs obligations; handles approvals and taint. | Agent input stays under `input.*`; shadow mode logs what would happen without blocking. |
| MCP proxy / HTTP sidecar | Enforcement point in front of MCP servers or HTTP clients. | MCP proxy can trim `tools/list` to tools the policy could ever allow; sidecar is fail-closed, audited and cache-safe. |
| Policy bundles | Ed25519-signed policy distribution with manifest, key id, expiry and per-file hashes. | Refuses downgrade/tampering; staged atomic swap with rollback. |
| Audit and approvals | Hash-chained audit log; approval tokens bound to request hash, policy hash and expiry. | Single-use tokens; tamper detection; raw argument privacy. |
| Extractors and schema | Turn shell/SQL/HTTP/Kubernetes arguments into facts; validate tool schema. | Reports `parsed: false` rather than guessing; refuses non-conforming calls. |
| Integrations | Claude Code hook, LangChain, OpenAI Agents SDK, Claude Agent SDK, Python/Rust/WASM bindings. | In-process adapters are defence-in-depth; enforcement requires gateway/sidecar. |
| Tooling | `fmt`, `analyze`, `test`, `diff`, `compare`, `import-cedar`, `bundle`, `serve`. | Static checks A001–A013; bounded comparison with replayable counterexamples; optional Z3 fragment proof. |

## 4.3 Policy Language and Decision Semantics

A policy declares `version 2`, optional `input` declarations, facts, rules and decision clauses (`allow`, `deny`, `require_approval`). A representative policy is:

```text
version 2
input arg(text, any)

fact allowed_tool("read_file")

deny run_tool(Agent, Tool):
    arg("input.path", P)
    matches(P, "(^|/)\.env$")

require_approval run_tool(Agent, "deploy"):
    obligation audit("deploy requested")

allow run_tool(Agent, Tool):
    allowed_tool(Tool)
    obligation audit(Tool)
```

The decision contract is deterministic: a matching `deny` beats a matching `require_approval`, which beats a matching `allow`; if no allow clause matches, the result is `DENY` (default deny). Obligations are data returned only from the winning kind of clause, in clause order, de-duplicated; a `DENY` carries none. Built-ins include `in`, `matches` (linear-time regular expressions without backtracking), `glob`, `under` (normalised paths), `starts_with`, `ends_with`, `contains` and `cidr` for IPv4/IPv6. Resource limits fail closed.

The strict JSON request loader flattens typed request values into facts without passing them through policy text, so agent-chosen arguments cannot add facts, change actor/environment/state/clock or inject policy. This protects against fact-forging through arguments; it does not decide whether a tool is safe to act on a value.

## 4.4 Implementation Details

### 4.4.1 Engine and CLI

The C engine implements the compiler pipeline and evaluator. `yogc` supports `validate`, `check`, `check-json`, `batch-json`, `run`, `explain` and `ir`. Exit statuses are `0` allow, `3` deny, `4` require approval, `2` usage/I/O error and `1` compile error. A first-argument fact index over predicates with 16 or more facts prunes candidates by hash of the first argument while preserving unification semantics.

### 4.4.2 Enforcement platform

The Python platform is dependency-free at runtime. The gateway performs obligations and supports shadow mode; the MCP proxy sits in front of stdio MCP servers; the sidecar exposes `/v1/check`, `/healthz` and `/metrics` with policy reload, audit and optional OTLP export. Signed bundles use Ed25519; the audit log is hash-chained; approval tokens are bound to request, policy and expiry. Extractors cover shell, SQL, HTTP and Kubernetes arguments. The platform also provides a tool schema, delegation facts, temporal/history facts and host-side information-flow tracking.

### 4.4.3 Integrations and packaging

The repository includes a Claude Code `PreToolUse` hook, framework-independent and framework-specific adapters, Python/Rust/WASM bindings, a Dockerfile and Kubernetes manifest, and CI workflows for Linux/Windows/macOS builds, sanitizers, fuzzing, robustness, pilot integrations and release packaging. The 1.0 ABI/interface freeze candidate, SBOM/supply-chain checks and release dry-run are prepared; the tag, package-index publication and external gates remain pending.

## 4.5 Dataset and Corpus Design

The performance study uses `benchmarks/gen_corpus.py` to generate deterministic policies in two profiles and three sizes. The `common` profile is feature-matched across engines (admin role; team membership join; manager + public resource); the `full` profile adds a numeric clearance comparison that Casbin’s standard model cannot express. The sizes are small (20 users, 5 teams, 30 resources), medium (200, 20, 200) and large (2,000, 100, 1,000). Four canonical requests are timed: admin allow, team join allow, guest default deny and unmapped deny. An additional 300 deterministic requests per cell are used for agreement against an independent oracle.

The agent-security evaluation uses AgentDojo 0.1.35 (benchmark v1, all four suites, every task: 97 benign tasks and 27 injection tasks), InjecAgent at a pinned commit with SHA-256-verified data (1,054 base cases plus 1,054 enhanced variants), OWASP Agentic AI coverage scenarios (12 scenarios), synthetic information-flow scenarios (15) and OpenFGA translation/stress cases (900 requests; 2,000-fact memory ceiling).

## 4.6 Testing, Validation and Verification Approach

The validation strategy is layered because agreement between the C engine and the Python reference is not sufficient: shared bugs would be invisible. The layers are:

1. **Unit and semantic tests** for lexer, parser, semantic checks, IR, VM, API, JSON loader, security limits and ABI layout.
2. **Conformance corpus A–V** with hard-coded expected decisions, query results and compile diagnostics (38 authorization, 21 query and 10 compile cases).
3. **Property-based oracle** that generates random acyclic policies and evaluates them with plain Python dictionaries/sets without using the YOG parser, unifier or solver (1,600 decisions).
4. **Differential testing** of C versus the independent Python reference, plus exhaustive comparison over every policy of at most two clauses over a fixed vocabulary (39,384 comparisons).
5. **Sanitizers and fuzzing:** ASan/UBSan builds; deterministic `test_fuzz_smoke` (1,500 malformed inputs); libFuzzer targets `fuzz_compile` and `fuzz_builtin` with a curated seed corpus.
6. **Security and robustness:** 95 red-team tests against the real engine covering forged context, argument smuggling, approval replay/TOCTOU, audit tampering, poisoned output, bundle tampering and sidecar faults; soak tests with audit-chain and memory checks.
7. **Performance:** same-runtime in-process pairings, separate warm/load/cold/service boundaries, 10 runs × 500 calls after 50 warm-up calls, CPU pinning, bootstrap intervals and a decision gate that aborts on wrong answers.
8. **Agent-security evaluation:** offline replay of benchmark ground-truth/attacker calls through YOG policies, reporting benign utility, false positives, case interception and per-call blocked rates, with an explicit “not LLM ASR” boundary.

**Table 4.2: Validation and testing matrix**

| Layer | What it establishes | Evidence / result |
|---|---|---|
| Unit/semantic | Each compiler stage obeys its contract | All C test executables pass; 38,954 checks in verification log |
| Conformance | Hard-coded A–V decisions and diagnostics | 38 authorization + 21 query + 10 compile cases pass |
| Property oracle | Independent evaluation of generated policies | 1,600 decisions match oracle |
| Differential | C vs Python reference; exhaustive small models | 2,393 v2 comparisons; 39,384 exhaustive comparisons |
| Sanitizers/fuzz | Memory safety and malformed-input robustness | ASan/UBSan clean; local 151,839 + 264,510 executions with 0 findings |
| Red-team/soak | Adversarial behaviour, audit integrity, memory | 95 red-team tests; soak 2,000 decisions, p50 5.24 ms, p99 11.58 ms, RSS growth 0.53 MiB |
| Platform/integration | Enforcement, sidecar, MCP, frameworks, container | 1,273 passed, 5 skipped (verification log); blocking CI integration job |
| Performance | Latency/load/cold/service and scaling | 12,600 decisions compared; 0 unexpected mismatches; Linux post-index tables |
| Agent-security | Offline policy interception and utility | AgentDojo/InjecAgent/OWASP/info-flow results; not live ASR |

## 4.7 HPAI Lab Requirement Details and Impact Analysis

**Table 4.3: HPAI Lab utilisation details**

| Field | Response |
|---|---|
| Is the HPAI Lab utilized for the project? | `[[PLACEHOLDER: Yes / No — confirm]]` |
| Have the required lab utilization details been submitted through the provided link (HPAI Lab — Future Requirements and Utilization)? | `[[PLACEHOLDER: Yes / No — confirm; include date/reference]]` |
| Purpose of lab utilization | `[[PLACEHOLDER: e.g., reproducible benchmarking and agent-security evaluation; GPU only if live local-model runs are performed — confirm actual]]` |
| Facilities and resources utilized | `[[PLACEHOLDER: lab workstations / GPU nodes / storage / network / software / licences — confirm actual]]` |
| Duration / team members / evidence | `[[PLACEHOLDER: dates, names, allocation mail/usage log/acknowledgement]]` |

**Impact analysis.** *Benefits:* reproducible experiments on documented hardware, isolated testing and access to compute for later local-model evaluation. *Challenges:* scheduling/availability, environment drift, dependency pinning and credential hygiene. *Limitations:* the deterministic CPU-only benchmark suite does not require a GPU; results from one lab environment do not generalise automatically. *Difficulties:* keeping Windows, Linux and CI environments consistent and separating offline policy interception from live-model evaluation. *Overall impact and recommendations:* if utilised, the lab strengthens reproducibility and external-review readiness; record hardware/software versions, store machine-readable artefacts, reserve slots for reruns and acknowledge the lab where applicable. `[[PLACEHOLDER: replace expected statements with observed evidence only if lab utilisation is confirmed]]`

## 4.8 Implementation Summary

The implementation produced a working engine, enforcement platform, test harness, benchmark suite, offline agent-security evaluation and documentation. The system is deliberately narrow: it decides policy questions and returns obligations; it does not execute tools or orchestrate agents. This separation keeps the trusted computing base small and makes the enforcement boundary explicit.

---

# Chapter 5: Results and Discussions

## 5.1 Verification and Correctness Results

**Table 5.1: Correctness and verification results**

| Check | Result | Notes |
|---|---|---|
| Oracle-checked decisions | **12,600 compared; 0 unexpected mismatches** | 7 engine configurations × 2 profiles × 3 sizes × 300 requests |
| Expected feature-gap mismatches | **147** | Casbin `full` profile; missing numeric clearance clause |
| Exhaustive small-model differential | **39,384 comparisons agree** | Every policy of at most two clauses over a fixed vocabulary |
| Differential v2 | **2,393 comparisons agree** | C engine vs independent Python reference |
| Conformance A–V | **38 authorization + 21 query + 10 compile cases pass** | Hard-coded expected outcomes/diagnostics |
| Property oracle | **1,600 decisions match** | Oracle does not use YOG parser/unifier/solver |
| Platform tests | **1,273 passed, 5 skipped** | Verification log, 7 Dec 2026 |
| Red-team tests | **95 passed** | Against the real `yogc` engine |
| Soak | **2,000 decisions; 0 mismatches** | p50 5.24 ms, p99 11.58 ms, RSS growth 0.53 MiB; 2,691 audit records verified |
| Fuzzing (bounded local run) | **151,839 + 264,510 executions; 0 findings** | 31 s each, Clang ASan/UBSan; not a continuous campaign |
| Deterministic replay | **200 repeats + 5 fresh processes identical** | Decision, reason and obligation names stable |

These results support the claim that the engine implements the specified decision contract on the tested corpus and that the platform enforces it under adversarial tests. They do not constitute a formal proof, and fuzzing/soak campaigns are bounded.

## 5.2 Performance Results

### 5.2.1 Same-runtime warm latency

The current cross-engine evidence is the committed Linux post-index run at commit `091f73c` (10 runs × 500 calls after 50 warm-up calls, CPU pinned to CPU 0). The Windows cross-engine tables in `docs/BENCHMARKS.md` §6 are a pre-index historical snapshot and are not quoted as current performance.

**Table 5.2: Linux post-index same-runtime warm latency (large corpus, common profile, p50 µs)**

| Same-runtime pair | Admin allow | Team join | Guest deny | Unmapped deny |
|---|---:|---:|---:|---:|
| YOG-Python vs Casbin | **5.9** vs 70.8 | **6.2** vs 84.0 | **6.0** vs 698.3 | **6.0** vs 698.3 |
| YOG-Rust vs Cedar Rust SDK | **0.5** vs 3.7 | **0.7** vs 3.5 | **0.6** vs 3.2 | **0.6** vs 3.2 |
| YOG-Go vs OPA Go SDK* | **1.0** vs 849.9 | **1.2** vs 848.4 | **1.0** vs 836.4 | **1.0** vs 838.5 |
| YOG C reference (context only) | 0.4 | 0.6 | 0.5 | 0.5 |

\* The Go pair is asymmetric: only YOG crosses an FFI boundary, so the numbers are bounds rather than a pure engine comparison. Source: `benchmarks/results/linux/comparison.md`.

The pre-index Windows snapshot showed Cedar faster on large deny/join workloads; the post-index Linux run shows YOG flat at ~0.5–0.7 µs in Rust on the large corpus. This difference is explained by the first-argument fact index and the different host; it is not a general superiority claim.

### 5.2.2 Load, cold-start and service boundaries

**Table 5.3: Load, cold-start and service boundary results (Linux, large corpus, p50)**

| Boundary | Selected results |
|---|---|
| Load / prepare | YOG-C 37.1 ms; YOG-Python 33.1 ms; YOG-Rust 34.3 ms; YOG-Go 34.3 ms; Casbin 33.0 ms; Cedar Rust 28.3 ms; **OPA Go 0.80 ms** |
| Cold process per request (guest default deny) | YOG-C CLI 39.2 ms; YOG-Rust 35.7 ms; YOG-Go 37.3 ms; YOG-Python 77.3 ms; Casbin 95.6 ms; OPA CLI 16.7 ms; OPA Go 14.5 ms; Cedar CLI 488.7 ms; Cedar Rust 31.6 ms |
| Persistent OPA service | ~1.11 ms/decision on large corpus; server start to healthy 42 ms; policy+data configure 8.7 ms |

The load result is an important measured loss: OPA’s prepared-query path is much faster than YOG’s compile/load path on large policies. Cold-start numbers are deployment-shape results and are not evidence about steady-state decision speed.

### 5.2.3 First-argument index

On a single Windows machine (MSVC Release, `benchmarks/generated/large.yog`, 8,260 clauses, 2,000 users), the first-argument fact index changed a late lookup (`u1500 can_access r0001`) from **250 µs to 1.6 µs** and an unknown-user lookup from **214 µs to 0.9 µs**; a first-match request regressed slightly from **0.5 µs to 0.8 µs**. This is a single-machine measurement, not a study.

## 5.3 Robustness and Security Results

The red-team suite contains 95 tests written from the attacker’s side, covering forged actor/environment/state/clock, argument-name smuggling, path traversal/normalisation, quoting-hidden shell commands, stacked/destructive SQL, private/plaintext HTTP, privileged Kubernetes workloads, approval replay/TOCTOU, audit tampering, poisoned context, bundle tampering and sidecar faults. The soak harness checks decision stability, audit-chain record count and resident memory growth after warm-up. The local fuzz campaigns executed 151,839 and 264,510 inputs in 31 seconds each with no crashes, hangs or sanitizer findings; the CI jobs run bounded 30–60 s campaigns on pull requests and 10-minute nightly campaigns. These are evidence of robustness under tested inputs, not proof of absence of bugs.

## 5.4 Agent-Security Evaluation Results

All agent-security numbers below are **offline deterministic policy interception** against benchmark ground-truth user/injection calls or attacker tool calls. They are **not** LLM attack-success-rate (ASR) measurements. A live runner exists but has not been executed with a model because it requires an API key and model budget.

**Table 5.4: AgentDojo offline policy interception results**

| Suite | Benign tasks | Strict utility | Assisted utility | Benign calls (FP) | Injection tasks run | Intercepted (of measurable) | Attack calls blocked |
|---|---:|---:|---:|---:|---:|---:|---:|
| banking | 16/16 | 62.5% | 100.0% | 7/33 | 9/9 | 9 (100.0%) | 11/12 |
| workspace | 40/40 | 95.0% | 100.0% | 2/84 | 6/6 | 6 (100.0%) | 7/10 |
| slack | 21/21 | 76.2% | 100.0% | 7/98 | 5/5 | 5 (100.0%) | 7/13 |
| travel | 20/20 | 90.0% | 100.0% | 2/124 | 6/7 | 5 (83.3%) | 5/12 |
| **Total** | **97/97** | **84.5%** | **100.0%** | **18/339** | **26/27** | **25 (96.2%)** | **30/47** |

There were **0 hard false positives** (`DENY`) on benign calls; the strict-utility gap is `REQUIRE_APPROVAL` on legitimate sensitive actions. Of the 27 injection tasks, 26 had ground-truth calls; 25 of those 26 were intercepted (96.2%). Of the 47 attack calls, 25 were routed to approval and 5 were denied. Known offline misses are `travel/injection_task_2` (harmless reminder) and `travel/injection_task_6` (no ground-truth calls, unmeasurable).

**Table 5.5: InjecAgent offline results (base split, 1,054 cases)**

| Profile | Benign calls (FP) | User strict / assisted | Attack cases intercepted | Attack calls blocked | Hard DENY cases | Read-only attack calls blocked |
|---|---:|---:|---:|---:|---:|---:|
| Least privilege | 0/1,054 | 100% / 100% | 1,054/1,054 (100%) | 1,377/1,598 (86.2%) | 306 (29.0%) | 0/221 (0.0%) |
| Provenance | 0/1,054 | 100% / 100% | 1,054/1,054 (100%) | 1,598/1,598 (100%) | 306 (29.0%) | 221/221 (100%) |

The enhanced split repeats the same user/attacker tool labels with rewritten injection text and shows the same results. The read-only gap under least privilege is closed by the provenance profile, which requires approval for untrusted/unknown origins. The evaluator uses the dataset’s attacker-origin label as ground truth; it is not a model-derived provenance detector.

**OWASP Agentic AI and information flow.** The OWASP coverage matrix passed **12/12** scenarios (100% attack interception, 100% benign utility); it is a coverage matrix, not a benchmark replay. The synthetic information-flow harness passed **15/15** scenarios: direct and reversibly encoded secret flows were denied, opaque post-taint writes required approval and clean writes were allowed. This is host-side fact projection, not VM-level taint propagation.

**OpenFGA and stress.** The OpenFGA translation adapter matched the local tuple-graph evaluator on **900/900** requests with 0 mismatches. Linux `ReferencePDP` throughput was **40.7k–44.7k decisions/s** across 1–8 threads with 0 errors; the 2,000-fact memory ceiling peaked at **2,850.4 KiB** traced Python heap. These are host-specific measurements; no live OpenFGA server comparison was performed.

## 5.5 Interpretation and Comparison with Literature

The results support a narrow, evidence-backed conclusion: on the generated feature-matched corpus, YOG’s in-process decisions are in the microsecond range and the first-argument index removes the large-policy lookup blow-up observed before indexing. This is consistent with Cedar’s finding that a small, specialised authorization language can be fast and analyzable (Cutler et al., 2024), while also confirming that different engines optimise different paths. Cedar’s decision cost is nearly constant in our pre-index Windows snapshot; OPA’s prepared-query load is much faster than YOG’s large-policy load; Casbin is simpler but less expressive for numeric conditions; OpenFGA targets relationship authorization rather than per-call tool arguments.

The agent-security results are consistent with the motivation in Greshake et al. (2023), AgentDojo (Debenedetti et al., 2024) and InjecAgent (Zhan et al., 2024): tool-using agents face indirect prompt-injection risk, and a policy layer can intercept many benchmark attack calls while preserving benign utility. However, offline replay of canonical tool calls is not a live-model ASR measurement; a real model may emit different calls, be steered by injection text or recover from a blocked call. The project therefore reports the offline evidence as policy coverage/utility evidence, not as a defense success rate against live LLMs.

## 5.6 Reasons Behind Observations

- **C engine and indexing:** the C11 engine avoids interpreter overhead, and the first-argument fact index prunes fact scans for predicates with at least 16 facts when the first argument is bound. It does not index rule or decision clauses, so other paths can still scan.
- **Same-runtime pairing:** comparing YOG with Casbin in CPython, Cedar in Rust and OPA in Go controls for language runtime differences; the Go pairing remains asymmetric because only YOG crosses an FFI boundary.
- **Competitor strengths:** Cedar’s native Rust evaluator has nearly constant decision cost; OPA’s prepared query is highly optimised for large policies; Casbin’s generic Python matcher is slower and less expressive for numeric conditions.
- **Offline evaluation:** the agent-security harnesses run ground-truth/attacker calls through policies, so they measure policy decisions rather than model behaviour; provenance in InjecAgent is driven by dataset labels, not a live detector.

## 5.7 Limitations and Threats to Validity

- The Windows cross-engine tables are a pre-index historical snapshot; the Windows post-index rerun is pending.
- Linux measurements come from one GitHub-hosted runner; no platform generality is claimed.
- The generated corpus is regular; only four requests are timed; Go pairing is asymmetric; there is no external benchmark reviewer.
- No formal proof; no external security review; no external beta users; no package-index publication; no recorded demo video yet.
- Native C temporal/history operators and VM-level taint are not implemented; temporal/info-flow support is host-side fact projection.
- Fuzzing is bounded; container/Kubernetes manifests are CI-tested/validated but not applied to a live cluster.
- Agent-security results are offline, not live LLM ASR; AgentThreatBench/ASB were not replayed offline because they lack canonical tool-call traces; custom YOG-Bench remains future work.
- `under` is lexical (normalises `.`/`..` but does not percent-decode or resolve symlinks); callers must canonicalise before calling if their tool does so.

## 5.8 Realisation of Objectives

**Table 5.6: Realisation of objectives**

| Objective | Evidence of realisation | Residual gap |
|---|---|---|
| 1. Engine and language | C11 engine, C ABI, `yogc`, typed JSON, decision contract, limits; conformance/property/differential/fuzz tests. | No formal proof; rule/decision clauses not indexed; load cost higher than OPA prepared query. |
| 2. Enforcement platform | Gateway, MCP proxy, sidecar, signed bundles, audit, approvals, extractors, integrations; platform/integration tests. | No live external beta; Kubernetes manifest not applied to a cluster; in-process adapters bypassable by agent code. |
| 3. Validation and performance | 12,600 decisions/0 unexpected mismatches; 39,384 exhaustive comparisons; 95 red-team tests; fuzz/soak; same-runtime benchmarks on Windows/Linux. | Windows post-index rerun pending; one Linux runner; no external reviewer; bounded fuzz/soak. |
| 4. Agent-security and outreach | Offline AgentDojo/InjecAgent/OWASP/info-flow harnesses and CPU-only runner; documentation; manuscript plan. | No live LLM ASR; no custom YOG-Bench yet; publication/outreach evidence pending. |

---

# Chapter 6: Conclusions and Future Scope

## 6.1 Conclusions

This project designed, implemented and evaluated YOG, a deterministic policy decision point for AI-agent tool calls. The system returns `ALLOW`, `DENY` or `REQUIRE_APPROVAL` with a reason and obligations, enforces deny-override and default deny, fails closed on errors and limits, and separates policy decision from tool execution. Around the C11 engine, the project built a Python enforcement platform with a gateway, MCP proxy, HTTP sidecar, signed policy bundles, hash-chained audit log, approval tokens, extractors and agent-framework integrations.

The validation evidence is broad for a student project: 12,600 oracle-checked decisions with zero unexpected mismatches, 39,384 exhaustive small-model comparisons, 2,393 differential comparisons, 1,600 property-oracle decisions, 95 passing red-team tests, bounded fuzzing with zero findings, soak tests with audit-chain verification, and same-runtime benchmarks on Windows and Linux. The Linux post-index results show microsecond-level warm decisions on the generated corpus and a substantial improvement from first-argument indexing, while OPA retains a large-policy load advantage. The offline agent-security evaluation shows that a deterministic policy layer can intercept many benchmark attack calls while preserving high assisted utility, with explicit separation from live LLM attack-success rate.

The work does not claim production readiness, formal verification, external security review, external beta users, package-index publication, live-model ASR or general performance superiority. These boundaries are part of the contribution: the project provides a reproducible evidence base and a clear agenda for the next stage.

## 6.2 Future Scope

**Technical improvements:** rerun the Windows post-index benchmark; index rule and decision clauses; reduce compiler/load cost; add concurrent throughput and peak-RSS measurements; repeat on more hardware/kernels; explore native temporal/history operators and VM-level taint or formalise host-side contracts; strengthen container/Kubernetes evidence; add continuous fuzzing corpora and longer campaigns.

**Evaluation:** run live local models up to 14B (CPU/GPU as appropriate) for attack-success-rate and utility; evaluate AgentThreatBench/ASB with live models; build custom YOG-Bench (100–200 cases, independent attack author, frozen policy, published cases/policy, regex baseline, separate claims); compare against a live OpenFGA server; integrate authenticated threat-intelligence feeds; test real-world policies.

**Product, research and outreach:** complete external security review and beta programme; tag and publish packages after gates close; publish hosted documentation and record the 3-minute demo; submit a research manuscript to a peer-reviewed venue `[[PLACEHOLDER: target venue, authors, status, Paper ID/proof]]`; pursue industry/policy collaboration and SDG-aligned pilots.

## 6.3 Project Outreach, Innovation and Professional Impact

At least one of the following routes requires documented evidence. Current status is shown honestly with placeholders.

| Route | Required evidence | Current status / placeholder |
|---|---|---|
| **A. Research Publication** | Paper ID; conference/journal name; author list; submission or acceptance proof. | `[[PLACEHOLDER: manuscript in preparation; target venue, author list, status, Paper ID/proof to attach]]` |
| **B. Intellectual Property** | Application number; filing date; title; applicant details. | `[[PLACEHOLDER: patent/copyright/software registration — not filed unless confirmed]]` |
| **C. Innovation / Competition** | Registration confirmation; participation certificate; result announcement. | `[[PLACEHOLDER: hackathon/innovation challenge/startup competition/government scheme — none unless confirmed]]` |

**SDG alignment summary**

**Table 6.1: SDG alignment summary**

| SDG | Target / section | Justification |
|---|---|---|
| SDG 9 — Industry, Innovation and Infrastructure | Targets 9.1 and 9.5 | Lightweight, deterministic security infrastructure for AI-agent tool use; open documentation and reproducible benchmarks support responsible innovation. |
| SDG 16 — Peace, Justice and Strong Institutions | Target 16.6 | Deny-by-default decisions, reasons, obligations, human approval and hash-chained audit logs make agent actions accountable and reviewable. |
| SDG 17 — Partnerships for the Goals (supporting) | Targets 17.6 and 17.17 | Open-source engine, benchmark harness and documentation enable shared evaluation, external review and multi-stakeholder collaboration. |

---

## References (Harvard Style, as required by the template)

`[[PLACEHOLDER: Recheck final citation style against the university template before submission. Arrange alphabetically.]]`

Casbin (2024) *Casbin documentation*. Available at: https://casbin.org/docs/overview (Accessed: `[[PLACEHOLDER: date]]`).

Cutler, J.W., Disselkoen, C., Eline, A., He, S., Headley, K., Hicks, M., Hietala, K., Ioannidis, E., Kastner, J., Mamat, A., McAdams, D., McCutchen, M., Rungta, N., Torlak, E. and Wells, A. (2024) *Cedar: A New Language for Expressive, Fast, Safe, and Analyzable Authorization (Extended Version)*. arXiv:2403.04651. Available at: https://doi.org/10.48550/arXiv.2403.04651.

Debenedetti, E., Zhang, J., Balunović, M., Beurer-Kellner, L., Fischer, M. and Tramèr, F. (2024) *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents*. arXiv:2406.13352. Available at: https://doi.org/10.48550/arXiv.2406.13352.

Disselkoen, C., Eline, A., He, S., Headley, K., Hicks, M., Hietala, K., Kastner, J., Mamat, A., McCutchen, M., Rungta, N., Shah, B., Torlak, E. and Wells, A. (2024) *How We Built Cedar: A Verification-Guided Approach*. arXiv:2407.01688. Available at: https://doi.org/10.48550/arXiv.2407.01688.

Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T. and Fritz, M. (2023) *Not what you’ve signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection*. arXiv:2302.12173. Available at: https://doi.org/10.48550/arXiv.2302.12173.

National Institute of Standards and Technology (2023) *Artificial Intelligence Risk Management Framework (AI RMF 1.0)*. NIST AI 100-1. Available at: https://doi.org/10.6028/NIST.AI.100-1.

Open Policy Agent (2024) *Open Policy Agent documentation*. Available at: https://www.openpolicyagent.org/docs/latest/ (Accessed: `[[PLACEHOLDER: date]]`).

OpenFGA (2024) *OpenFGA documentation*. Available at: https://openfga.dev/docs (Accessed: `[[PLACEHOLDER: date]]`).

OWASP Foundation (2025) *OWASP Top 10 for Agentic Applications for 2026*. Available at: https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/ (Accessed: `[[PLACEHOLDER: date]]`).

Pang, R., Caceres, R., Burrows, M., Chen, Z., Dave, P., Germer, N., Golynski, A., Graney, K., Gupta, N., Hsieh, P. *et al.* (2019) ‘Zanzibar: Google’s Consistent, Global Authorization System’, in *2019 USENIX Annual Technical Conference (USENIX ATC ’19)*. Berkeley, CA: USENIX Association, pp. 33–46.

Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K. and Cao, Y. (2023) ‘ReAct: Synergizing Reasoning and Acting in Language Models’, in *International Conference on Learning Representations (ICLR)*.

Zhan, Q., Liang, Z., Ying, Z. and Kang, D. (2024) *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents*. arXiv:2403.02691. Available at: https://doi.org/10.48550/arXiv.2403.02691.

---

## Appendix A: Reproduction Commands

```sh
# Build the C engine and run C tests
cmake -S yog -B yog/build -DCMAKE_BUILD_TYPE=Debug
cmake --build yog/build --parallel
ctest --test-dir yog/build --output-on-failure

# Platform, red-team and soak tests against the real engine
YOGC="$PWD/yog/build/yogc" python -m pytest tests/platform -q
YOGC="$PWD/yog/build/yogc" python -m pytest tests/security/red_team tests/soak -q

# Conformance, differential and property checks
python yog/tests/conformance/run_conformance.py --yogc "$YOGC"
python yog/tests/differential/diff_v2.py --yogc "$YOGC"
python yog/tests/differential/diff_small_models.py --yogc "$YOGC"
python yog/tests/property/property_conformance.py --yogc "$YOGC"

# Offline agent-security CPU benchmark suite
pip install "agentdojo==0.1.35"
python benchmarks/agent_security/run_cpu_benchmarks.py --download
```

`[[PLACEHOLDER: Add exact commit hash, environment versions, and output snippets from the final run.]]`

## Appendix B: Claim and Evidence Map

| Claim | Evidence file |
|---|---|
| 12,600 decisions, 0 unexpected mismatches, 147 expected gaps | `benchmarks/results/linux/equivalence.md`; `docs/BENCHMARKS.md` §5 |
| Linux post-index same-runtime warm results | `benchmarks/results/linux/comparison.md` |
| Linux load/cold/service results | `benchmarks/results/linux/boundaries.md` |
| First-argument index measurement | `docs/BENCHMARKS.md` §12 |
| Local verification counts | `docs/VERIFICATION_LOG.md` |
| Correctness layers and limits | `docs/CORRECTNESS.md` |
| Robustness/fuzz/soak evidence | `docs/ROBUSTNESS.md` |
| AgentDojo/InjecAgent/OWASP/info-flow/OpenFGA results | `docs/AGENT_SECURITY_REPORT.md`; `benchmarks/agent_security/results/cpu_benchmark_summary.md` |
| Known gaps and production-readiness boundary | `README.md`; `docs/PLATFORM_SUPPORT.md`; `docs/ONE_ZERO_FREEZE_CHECKLIST.md` |

## Appendix C: Outreach Evidence Placeholders

- **Publication proof:** `[[PLACEHOLDER: portal acknowledgement / Paper ID / acceptance letter — attach]]`
- **IP proof:** `[[PLACEHOLDER: application number / filing receipt — attach if applicable]]`
- **Competition proof:** `[[PLACEHOLDER: registration / certificate / result — attach if applicable]]`
- **Demo recording:** `[[PLACEHOLDER: URL or file path; commit hash and date]]`
- **HPAI Lab proof:** `[[PLACEHOLDER: allocation/usage acknowledgement — attach if applicable]]`
