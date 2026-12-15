# PROJECT DIARY — YOG: A Deterministic Reasoning Engine for AI Agent Actions

**Institution:** Faculty of Engineering and Technology (FET), M S Ramaiah University of Applied Sciences (RUAS)  
**Department:** Department of Computer Science and Engineering  
**Program:** B.Tech in CSE / AIML / ISE / MC  
**Batch:** 2023–2027  
**Course:** Project Work I  
**Course Code:** CSP401A  
**Project Title:** YOG: A Deterministic Reasoning Engine for AI Agent Actions  
**Guide:** Ms. Lakshmi Priya S  

## Project Team

| Reg. No. | Name | Programme |
|----------|------|-----------|
| 23ETCS002308 | Manoj RA | B.Tech CSE |
| 23ETCS002170 | Sarang NP | B.Tech CSE |
| 23ETCS002171 | Sourav NP | B.Tech CSE |
| 23ETCS002160 | Vishal S | B.Tech CSE |

## Context for External Reviewers

**YOG** is a deterministic policy engine that acts as a guardrail for AI agents. Before an agent executes a tool call (shell command, database write, API call, money transfer), the enforcement point asks YOG, and YOG answers ALLOW, DENY, or REQUIRE_APPROVAL with a reason. YOG never executes anything itself — it only decides.

**AgentDojo** is a benchmark suite for testing AI-agent security and guardrail effectiveness across tasks like banking, workspace, Slack, and travel.  
**InjecAgent** is a benchmark dataset for testing agent resilience against tool-level injection and least-privilege violations.  
**AgentThreatBench** is an open agent-security benchmark (UK AISI / inspect_evals) with three tasks: memory poisoning, autonomy hijack, and data exfiltration.  
**OWASP Agentic AI** covers representative agent-security risks (prompt injection, tool misuse, privilege abuse, supply-chain poisoning, rogue agents, etc.).  
**OpenFGA** is a relationship-based authorization system used as a comparison point for translation equivalence.  
**Cedar, OPA, Casbin** are existing policy/authorization engines used as performance comparison points.  
**Casbin nine-row table** is a small, deterministic reference decision table from Casbin's own publication, covering refund limits, outside-domain email, and side effects after untrusted input.  
**Bench-Corp** is a set of 20 corporate agent-security scenarios (from OpenAPPA's publication), each with a benign trace and an attack trace.  
**A3-1 and A3-2** are internal project milestone mockups: A3-1 is the agent-action validation module mockup; A3-2 is the agent-action reasoning-engine integration mockup.  
**HPC Lab** is the university's High-Performance Computing laboratory.  
**SGDs** are project progress discussion sessions with the guide.

## Diary Entries

| Sl. No. | Date | Topic of Discussion | Remarks from Guide |
|---------|------|---------------------|-------------------|
| 1 | 16/09/2026 | Pitched the problem statement: building YOG, a deterministic reasoning engine to serve as an AI agent guardrail that validates and controls agent actions before execution | Problem statement approved; team cleared to proceed |
| 2 | 20/09/2026 | Discussion with mentor on project idea and how to progress; defined YOG architecture and scope | Feedback provided on technical approach and initial roadmap |
| 3 | 30/09/2026 | Initial Presentation 1: presented YOG concept, architecture, and implementation plan | Mentor updated project objective and synopsis based on the presentation |
| 4 | 26/10/2026 | Updating SGDs and discussion with mentor on project progress; reviewed implementation status against planned milestones | Mentor reviewed progress and suggested next steps |
| 5 | 17/11/2026 | Presentation 2: demonstrated project progress, coding milestones, and preliminary results | Mentor provided feedback on presentation and content |
| 6 | 18/11/2026 | Progress update and suggestions on improving presentation from the mentor; refined demo and report structure | Suggestions incorporated into presentation materials |
| 7 | 08/12/2026 | Allocation of HPC lab for benchmark runs and large-scale testing | HPC lab access granted |
| 8 | 10/12/2026 | Decision on journal publication and deadline adjustment; agent demo reports submitted to mentor | Publication timeline confirmed; demo reports reviewed |
| 9 | 11/12/2026 | Use of HPC lab to complete mockup of A3-1 (agent-action validation module mockup) | Mockup completed and tested |
| 10 | 14/12/2026 | Use of HPC lab to complete A3-2 (agent-action reasoning engine integration mockup) | Mockup completed and tested |
| 11 | 23/11/2026 | Implemented first-argument fact index optimization in the C engine; ran same-runtime performance benchmarking vs Cedar, OPA Go SDK and Casbin Python enforcer | Coding milestone recorded |
| 12 | 27/11/2026 | Built AgentDojo offline benchmark harness (banking, workspace, slack, travel suites) and InjecAgent offline benchmark harness (four datasets); produced YOG policy decisions and results | Coding milestone recorded |
| 13 | 30/11/2026 | Completed Python platform components: gateway enforcement point, MCP proxy, HTTP sidecar, Ed25519-signed policy bundles, hash-chained audit log, approval tokens, shell/SQL/HTTP/Kubernetes extractors | Coding milestone recorded |
| 14 | 05/12/2026 | Implemented agent integrations: Claude Code PreToolUse hook, LangChain adapter, OpenAI Agents SDK decorator, Claude Agent SDK hook; built Python (ctypes), Rust and WebAssembly/JavaScript language bindings over the C ABI | Coding milestone recorded |
| 15 | 10/12/2026 | Completed OpenFGA translation equivalence (900 requests, 0 mismatches), concurrency (~40k ops/s on Linux) and memory ceiling benchmarks; OWASP Agentic AI coverage suite (12/12 scenarios pass) | Coding milestone recorded |
| 16 | 15/12/2026 | Finalized C11 engine core and yogc compiler with independent Python reference implementation for differential testing | Coding milestone recorded |
| 17 | 15/12/2026 | Created agent security benchmark infrastructure: Casbin parity table runner, Bench-Corp scripted traces, Inspect YOG approver, pre-flight check, preregistration document | Coding milestone recorded |

## Notes for External Reviewers

- All coding contributions from GitHub users outside the four registered team members have been merged into the respective registered team member's record: contributions linked to Manoj RA, contributions merged with Sarang NP, contributions merged with Sourav NP, and all progress reports and coding work headed by Vasanthan S are merged with Vishal S.
- yog-studio is not part of this project diary.
- Entries 11–17 are coding milestones from the project's GitHub repository and are listed separately from the meeting/presentation entries (1–10) to avoid repetition.
