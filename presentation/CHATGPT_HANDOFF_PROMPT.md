# ChatGPT Handoff Prompt — Verification + Visual Design

Use the prompt below together with:
- `presentation/YOG_Final_PPT_Content.md`
- `presentation/YOG_BTech_Thesis_Draft.md`
- Repository: https://github.com/yog-AGuardrailSystem/yog_engine

---

## Prompt to give ChatGPT

You are a **fact-checking presentation designer and academic editor**. Build a polished 19-slide B.Tech presentation and a Word thesis draft from the supplied content, but **verify every factual/technical claim against the YOG repository before using it**. Do not invent metrics, publications, patents, deployments, lab usage, credentials, dates or results.

### 1. Repository and evidence baseline

- Repository: `https://github.com/yog-AGuardrailSystem/yog_engine`
- Main evidence baseline: `main` at `d671adb` (18 Dec 2026).
- CPU-only agent-security benchmark work: branch `feat/agent-security-cpu-bench` at `553cd87` (20 Dec 2026).
- Important: there is **no v1.0.0 git tag** in the repository at this baseline; only `v0.1.0-alpha.1` exists. The repo contains a **1.0 ABI/interface freeze candidate and release dry-run**, with external review, beta, tag and package-index publication still pending. Never describe v1.0.0 as published/released.
- Nothing is published to PyPI, crates.io or npm. There has been no external security review and no external beta users.
- The project is explicitly **experimental, not production-ready**.

### 2. Source-of-truth files to check

Open these files in the repository and cross-check the deck/thesis claims:

| Topic | Files |
|---|---|
| Project overview, features, known gaps, commands | `README.md` |
| Claim definitions and verification | `docs/CLAIMS_VERIFICATION.md`, `docs/VERIFICATION_LOG.md` |
| Language/decision semantics and limits | `docs/SPEC.md`, `docs/COMPILER.md`, `docs/INTERFACES.md` |
| Architecture / plain-language tour | `docs/ARCHITECTURE_CHEATSHEET.md` |
| Security, threat model, operations | `docs/SECURITY.md`, `docs/THREAT_MODEL.md`, `docs/OPERATIONS.md` |
| Correctness/testing layers | `docs/CORRECTNESS.md` |
| Robustness (fuzz/red-team/soak) | `docs/ROBUSTNESS.md` |
| Benchmarks and caveats | `docs/BENCHMARKS.md`, `docs/PREREGISTRATION.md`, `docs/BENCHMARK_REVIEW.md`, `docs/RESEARCH.md` |
| Linux benchmark evidence | `benchmarks/results/linux/comparison.md`, `boundaries.md`, `equivalence.md`, `validation.md`, `stress-linux.md`, `versions.json` |
| Windows benchmark evidence (pre-index historical caveat) | `benchmarks/results/comparison.md`, `boundaries.md`, `equivalence.md`, `validation.md` |
| Agent-security benchmarks and limits | `docs/AGENT_SECURITY_REPORT.md`, `benchmarks/agent_security/results/cpu_benchmark_summary.md`, `benchmarks/agent_security/README.md` |
| Comparison with Cedar/OPA/OpenFGA/Casbin | `docs/COMPARISON.md` |
| Platform support and evidence limits | `docs/PLATFORM_SUPPORT.md` |
| Roadmap/status | `docs/ROADMAP.md`, `docs/COMPLETION_STATUS.md` |
| Release/freeze gates | `docs/ONE_ZERO_FREEZE_CHECKLIST.md`, `docs/RELEASE_DRY_RUN.md`, `CHANGELOG.md` |
| Demo script | `docs/DEMO.md`, `docs/QUICKSTART.md` |
| HPAI/outreach/publication | No evidence in repo; keep placeholders and ask the team to confirm. |

### 3. Verification commands

Run or reason from these commands if you have repository access:

```sh
git log -1 --format='%H %ad %s' --date=iso origin/main
git log -1 --format='%H %ad %s' --date=iso HEAD
git tag -l
git show origin/main:docs/BENCHMARKS.md
git show origin/main:docs/AGENT_SECURITY_REPORT.md
git show origin/main:benchmarks/results/linux/comparison.md
git show origin/main:benchmarks/results/linux/boundaries.md
git show origin/main:benchmarks/results/linux/equivalence.md
git show origin/main:docs/CORRECTNESS.md
git show origin/main:docs/VERIFICATION_LOG.md
git show origin/main:docs/ROBUSTNESS.md
git show origin/main:docs/ONE_ZERO_FREEZE_CHECKLIST.md
```

If a local checkout and toolchain are available:

```sh
cmake -S yog -B yog/build -DCMAKE_BUILD_TYPE=Debug
cmake --build yog/build --parallel
ctest --test-dir yog/build --output-on-failure
YOGC="$PWD/yog/build/yogc" python -m pytest tests/platform -q
YOGC="$PWD/yog/build/yogc" python -m pytest tests/security/red_team tests/soak -q
python yog/tests/conformance/run_conformance.py --yogc "$YOGC"
python yog/tests/differential/diff_v2.py --yogc "$YOGC"
python yog/tests/differential/diff_small_models.py --yogc "$YOGC"
python yog/tests/property/property_conformance.py --yogc "$YOGC"
python benchmarks/agent_security/run_cpu_benchmarks.py --download
```

If you cannot run commands, read the committed Markdown/JSON files and cite them in your own notes; do not silently “fill in” missing numbers.

### 4. Claims that MUST be preserved accurately

- Decision contract: **`DENY > REQUIRE_APPROVAL > ALLOW > default deny`**; unknown action is denied; fail-closed on errors/limits/malformed requests.
- YOG **never executes tools**; it is a policy decision point. The enforcement point (gateway/MCP proxy/sidecar/hook) holds credentials and performs obligations.
- **12,600** decisions compared against the independent oracle; **0 unexpected mismatches**; **147 expected feature-gap mismatches** (Casbin `full` profile, missing numeric clearance clause).
- **39,384** exhaustive small-model comparisons; **2,393** differential v2 comparisons; **1,600** property-oracle decisions; conformance **38 authorization + 21 query + 10 compile** cases.
- **95** red-team tests; **1,273 passed, 5 skipped** platform tests in the verification log; soak **2,000 decisions**, p50 5.24 ms, p99 11.58 ms, RSS growth 0.53 MiB; bounded fuzzing 151,839 + 264,510 executions with 0 findings (31 s each, local run).
- Benchmark fairness: same-runtime pairings; separate warm/load/cold/service boundaries; **Go pairing is asymmetric** (only YOG crosses FFI); **Cedar was faster on large deny/join in the pre-index Windows snapshot**, while the **Linux post-index run** shows YOG flat at ~0.5–0.7 µs in Rust on the large corpus. Do not make a general “YOG faster than Cedar/OPA” claim.
- **OPA prepared-query load is much faster** than YOG’s large-policy load (~0.8 ms vs ~33–37 ms on the Linux large corpus). Report this as a measured YOG loss.
- **Windows cross-engine tables in `docs/BENCHMARKS.md` §6 are a pre-index historical snapshot**; do not quote them as current performance. Use the Linux post-index tables as current cross-engine evidence, with the commit `091f73c` and caveats.
- Agent-security results are **offline deterministic policy interception**, **not LLM attack-success-rate (ASR)**. Live runner exists but has not been run with a model.
  - AgentDojo: 97/97 benign tasks; strict utility 84.5%; assisted utility 100%; 0 hard false positives; 26/27 injection tasks run and 25/26 measurable tasks intercepted (96.2%); 30/47 attack calls blocked (25 approval + 5 deny).
  - InjecAgent base 1,054: least-privilege — 100% user utility, 0/1,054 benign FP, 1,054/1,054 cases intercepted, 1,377/1,598 attack calls blocked (86.2%), 0/221 read-only blocked; provenance — 1,598/1,598 attack calls blocked (100%), 221/221 read-only blocked.
  - OWASP Agentic AI: 12/12 scenarios (coverage matrix, not benchmark replay); info-flow: 15/15 synthetic scenarios.
  - OpenFGA: 900/900 requests, 0 mismatches; Linux throughput 40.7k–44.7k ops/s (1–8 threads); 2,850.4 KiB peak traced heap for 2,000 facts. No live OpenFGA server comparison.
- **No formal proof**, no external security review, no external beta, no package-index publication, no demo video recorded, no live LLM ASR, no native C temporal/history or VM-level taint (host-side projection only). Container/Kubernetes manifests are CI-tested/validated but not applied to a live cluster.
- v1.0 freeze candidate/ABI freeze/release dry-run exists, but tag/publication/external gates are pending. Do not say “v1.0.0 released”.

### 5. Placeholders and honesty rules

- Preserve every `[[PLACEHOLDER: ...]]` visibly (yellow highlight in PPT/Word) until the team supplies evidence.
- Never fabricate a publication, Paper ID, acceptance, patent application, competition result, HPAI Lab usage, submission link, demo recording URL or external reviewer.
- For outreach slide 17 and thesis outreach section: present Route A (research publication) as **in preparation**, with placeholders for title, venue, authors, status, Paper ID/proof. Keep B and C as conditional/not filed unless evidence is provided.
- For HPAI Lab slides 11–12: keep Yes/No, submission link, purpose, facilities and evidence as placeholders. If the answer is “No”, say so honestly and state that the CPU-only suite ran on team machines/CI.
- Phrase future/in-progress work ambitiously but vaguely: “manuscript in preparation”, “planned external review and beta”, “live local-model evaluation planned”, not “submitted/accepted/published”.
- Keep the “experimental, not production-ready” boundary visible in the conclusion/limitations.

### 6. Visual design instructions for the PPT

- Format: 16:9, 19 slides matching `Slides content.txt` exactly. Add backup slides only after slide 19.
- Style: formal academic/engineering, dark navy (#0B1F3A), teal (#0E7C86), amber (#D98E04), red (#B42318), green (#157F3B), light grey background (#F5F7FA). Use Calibri/Inter/Segoe UI; title 28–34 pt, body 16–20 pt, table 10.5–12 pt; high contrast.
- Use a consistent top-left slide title and small footer with slide number and section name.
- Visuals: clean vector-style diagrams (architecture, request flow, decision lattice, validation pyramid, benchmark bar charts on log scale), tables, KPI cards, icons. Avoid stock robot clip art, cheesy AI brains, or cluttered 3D graphics.
- Slide 7 architecture: use only real components (gateway, MCP proxy, sidecar, Claude hook, C11 engine, signed bundles, audit, approvals, extractors, telemetry). Do not invent “Policy Store” or “Integration Layer”. Draw a dashed trust boundary showing the agent does not hold tool credentials.
- Slide 9 chart: log-scale grouped bars for large-corpus deny latency: Python YOG 6.0 vs Casbin 698.3 µs; Rust YOG 0.6 vs Cedar 3.2 µs; Go YOG 1.0 vs OPA 836.4 µs. Label “Linux post-index, same-runtime, p50 µs; Go pair asymmetric; not a general superiority claim”.
- Slide 14 demo: storyboard/terminal panels with exact commands and a QR code placeholder. Keep the “Known gaps” panel visible.
- Include speaker notes for every slide; keep on-slide text concise and put detail in notes.
- Highlight all placeholders in yellow; add a small legend on placeholder-heavy slides.
- References: APA 7 on slide 18 (as required by the slide template). Do not add references that are not real; verify titles/authors/DOIs.

### 7. Word thesis instructions

- Follow `B.Tech Project Template.docx` structure: title page, declaration, acknowledgements, abstract (3 paragraphs, each ≤80 words), TOC, list of tables/figures, abbreviations, Chapters 1–6, outreach/innovation, references, appendices.
- Formatting: Calibri; Heading 1 16 pt bold, Heading 2/3 12 pt bold; body 12 pt; 1.5 line spacing; justified body; table/figure captions; page numbers; Harvard referencing style (as specified in the template).
- Include at least 10 literature sources in the review and table 2.1; keep critical review, research gaps, RQs and problem formulation.
- Include HPAI Lab section 4.7 with placeholders; SDG table in Chapter 6 or appendix; outreach section with placeholders.
- Use the markdown draft `presentation/YOG_BTech_Thesis_Draft.md` as the content base and produce a clean `.docx`; do not overwrite the original template.
- Keep all numbers/caveats consistent with the PPT and repository evidence.

### 8. Output expectations

1. A `.pptx` with 19 slides + speaker notes + backup slides.
2. A `.docx` thesis draft with formatted tables/figures/placeholders.
3. A short “verification log” listing each claim checked against which repository file, and any claim you could not verify (keep as placeholder or remove).
4. Do not silently change evidence-backed numbers. If you find a discrepancy, flag it and use the repository source-of-truth value.
