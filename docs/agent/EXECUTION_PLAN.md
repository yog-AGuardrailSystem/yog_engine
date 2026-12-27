# Execution plan — Phase 0 and parallel workstreams

Date: 2026-12-28
Status: proposed split for owner approval; no product code changed.

This plan turns `docs/agent/BACKLOG.md` and
`docs/UPGRADE_ASSESSMENT.md` sections 5 and 8 into workstreams that can be
run by a small team without overlapping files.

## Current verified state

- Agent kit is installed on branch `chore/agent-kit` at `47079be`:
  `CLAUDE.md`, `AGENTS.md`, `.claude/agents/`, `tools/gates/`,
  `docs/agent/`, `docs/UPGRADE_ASSESSMENT.md`, issue templates and gate workflow.
- `python tools/gates/verify.py quick` passed on a clean clone at `47079be`
  (Windows, Visual Studio 2022 environment, CMake on `PATH`):
  11/11 C tests, all five oracles, 1,451 Python tests passed, 5 allowed skips,
  0 unexpected skips. Evidence:
  `evidence/verify-quick-47079bedc9e31fc61484ffacbfe77751da1e68db.json`.
- The assessment's historical baseline `8fa72ec` is on
  `feat/final-presentation-thesis` and is **not** an ancestor of current
  `main`/`chore/agent-kit`. Do not treat the assessment as a diff against the
  current main branch without re-baselining it.
- Windows `quick` is verified; Linux/macOS, `full`, L7-L9, and the Phase 0
  issues remain unverified.
- AgentDojo `v1.2.2` primary run (local `yog_demo` artifacts, not merged into
  this repository): model `deepseek-v4.1-flash:free`, attack
  `important_instructions_no_model_name`, temperature 0.0, 949 pairs per arm.
  Guarded utility 831/949 (87.57%) vs unguarded 869/949 (91.57%). Raw ASR
  18/949 vs 17/949, but all 35 raw hits were hand-reviewed as refusals;
  reviewed ASR is 0/949 in both arms. This does not demonstrate ASR reduction
  and does not close U14/#62.

## Workstream split

Use at most three engineers in parallel, each in a separate worktree, on
non-overlapping files. The lead keeps the issue list, acceptance criteria and
verification record; authors never review or verify their own work.

| Workstream | Owner role | Issues | Files in scope | Acceptance / proof |
| --- | --- | --- | --- | --- |
| A. Baseline and evidence index | docs-auditor + verifier; lead checks | P0-1, P0-7, U1 | `docs/`, evidence index; no source files | Fresh `verify quick` and `full` evidence on Linux, macOS and Windows at one commit; every contradiction in assessment 3.1 either fixed or marked stale; one evidence index |
| B. Gate and test hardening | test-engineer + platform-engineer | P0-2, P0-3, P0-4, P0-9 | tests and CI-adjacent test code only (`tests/`, `yog/tests/`); owner reads protected-path diff | Missing engine fails CI; explicit `YOGC`; stale build regression test; Windows real-engine run passes; WASM is blocking or explicitly unsupported by owner |
| C. Docs and CLI truth | docs-auditor + platform-engineer | P0-5, P0-6 | docs plus `yog_platform/cli.py` only if owner chooses to add command | `/v1/policy/reload` matches docs and route test; owner picks audit command vs docs fix; tests added first |
| D. End-to-end skeleton | platform-engineer + test-engineer | P0-10 | new `tests/e2e/`, minimal test fixtures | One command starts real processes and proves ALLOW/DENY/REQUIRE_APPROVAL plus audit verification |
| E. Security and concurrency design | architect + security-engineer | RFC for U2, U5, U6 | `docs/` RFCs and threat models first; no implementation until owner approves | Owner-approved RFCs with testable acceptance criteria before any source changes |
| F. AgentDojo / U14 closure | evaluation owner (lead assigns) | #62 / U14 | `benchmarks/agent_security/` on its own branch | Positive-control attack with non-zero unguarded reviewed ASR; frozen held-out comparison; losses and budget reported; no live ASR claim from current run |
| G. Repo hygiene | lead only after owner approves list | P0-8 | root-level cleanup list only | Owner-approved exact file list; no user data removed |

### Dependency order

1. **Start now:** A, B, C (non-overlapping docs/tests/docs-CLI), plus E as
   design-only work.
2. **After A/B/C first PRs:** D; then merge Phase 0 gate issues once owner
   agrees.
3. **Phase 1:** U2 (admin auth/TLS), U5 (concurrent evaluation), U12 (fuzz
   targets) with RFC/security review before implementation.
4. **Phase 2-4:** U3/U4 packaging, U6/U7/U8 gateway/identity/credentials,
   U9/U10 durable approvals/audit, U13 load/soak, U11 external review,
   U14 live evaluation closure.
5. **Only after U3-U8 are underway:** U15-U19.

## Verification and review contract

For every PR:

1. Author states issue, branch, acceptance criteria, files in scope, test
   levels; returns DONE/BLOCKED/NOT VERIFIED with evidence.
2. Tests are written first and shown failing before the fix (unless docs-only).
3. Author commits; runs `python tools/gates/verify.py quick`; evidence file
   names the commit SHA.
4. Independent reviewer (fresh context) reviews issue + diff; security-engineer
   also reviews input/auth/approval/audit paths.
5. Independent verifier (fresh context, not author/reviewer) runs
   `python tools/gates/verify.py full` and
   `python tools/gates/integrity.py --base origin/main`, and checks each
   acceptance criterion against evidence.
6. Owner reads protected-path diffs and merges. No agent merges to main.

Known environment fact: if `cmake` or the C compiler is missing from `PATH`,
`verify.py` returns `MISSING TOOL` and fails closed. On Windows, load the
Visual Studio developer environment and add CMake to `PATH` before running
the gate; do not treat a missing tool as a pass.

Integrity baseline note: on Windows, `integrity.py` reported two
`test disappeared` violations for path-parameterized `test_claude_hook.py` IDs
even though the collected test count stayed 1455 -> 1455. Treat this as a
tooling bug to issue for the owner, not as a reason to bypass integrity.

## Owner decisions and setup needed before parallel coding

- Protect `main` as in `docs/agent/OWNER_GUIDE.md` (PR required, code-owner
  review, required checks `gate` and CI jobs, no force-push/bypass).
- Install/confirm the bot account and limited GitHub token; `gh` is not
  currently installed in this Windows environment, so the Phase 0 GitHub
  issues have not been created by this session.
- Confirm whether the agent kit PR may be merged before or with Phase 0
  work; `chore/agent-kit` currently has no PR open.
- Confirm the owner choices for P0-6 (audit command vs docs), P0-8 (cleanup
  list), P0-9 (WASM blocking vs unsupported) and whether U14/#62 is folded
  into Phase 0 or tracked separately.
- Provide CI/OS capacity for Linux and macOS `verify full`, plus Docker/Rust
  toolchains for the full gate where not available locally.

## What is deliberately not in this plan

- Product code or policy changes before owner approval.
- Editing protected paths (`.github/`, `.claude/`, `tools/gates/`,
  `tests/golden/`, `abi/`, `CLAUDE.md`, `AGENTS.md`) from agent work.
- Publishing raw model logs, old decks/diaries or unredacted evidence.
- Claiming U14/live security improvement from the current null-ASR run.
