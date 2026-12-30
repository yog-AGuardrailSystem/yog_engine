# P0-8: Root Directory Cleanup Proposal (For Owner Approval)

Status: **PROPOSAL ONLY — no files have been deleted.**
Branch: `feat/p0-7-evidence-index` (base `a13dc28`).
Owner action required: approve the exact removal list below before any cleanup
PR deletes files (see `CLAUDE.md` and `docs/agent/BACKLOG.md` P0-8).

## Method

Every root-level candidate file was inspected directly and searched across the
entire tracked repository using:

```powershell
git grep -n -E "(hi\.py|package_1_readme\.md|demo\.yog|all_examples\.yog|yog_cli\.py)" -- .
```

(`demo\.yog` was additionally re-checked with a non-identifier boundary
`(^|[^0-9a-zA-Z_])demo\.yog` to exclude `examples/v2_demo.yog`.)

---

## 1. Safe-to-Remove Candidates (Zero Code/Test/Doc Dependencies)

| File | Size | Contents / purpose | References found in repo | Recommended action |
| --- | ---: | --- | --- | --- |
| `hi.py` | 22 B | `print("hello world")` scratch file | Only `docs/agent/BACKLOG.md:30` (lists it as clutter) | **Remove** |
| `package_1_readme.md` | 6,267 B | Old "Python Packaging and Testing Guide" referencing obsolete `import yog; yog.load_policy('all_examples.yog')` and `.\yog_cli.py` (superseded by `README.md` and `docs/QUICKSTART.md`) | Only `docs/agent/BACKLOG.md:30` (lists it as clutter) | **Remove** (or move to archive if owner wants historical copy) |
| `demo.yog` | 388 B | Minimal 15-line v1 policy (`role`/`sandboxed`/`safe_command`/`destructive_command`) | **0 references** (matches in `tests/platform/test_tooling.py` are `examples/v2_demo.yog`, a different file) | **Remove** (or move under `examples/` if owner wants to keep it) |

---

## 2. Files to KEEP (Referenced by Tests, Docs, Tooling, or Core Build)

| File | Size | Why it must be kept | Key references |
| --- | ---: | --- | --- |
| `all_examples.yog` | 14,735 B | Canonical v1 demonstration and conformance policy corpus | `tests/platform/test_tooling.py:11`, `tests/test_yog_cli.py:9`, `yog/tests/conformance/cases.json:2`, `yog/tests/conformance/run_conformance.py:26`, `yog/tests/differential/diff_vs_python.py:26`, `yog/tests/engine/test_regression.py:9`, `yog/tests/engine/test_yog.py:8`, `yog/tests/agent/agent_demo.py:23`, `yog/tests/agent/mock_agent_demo.py:17`, `yog_cli.py:19`, `yog/README.md:84`, `docs/COMPILER.md`, `docs/CORRECTNESS.md`, `docs/ARCHITECTURE_CHEATSHEET.md` |
| `yog_cli.py` | 2,277 B | Thin CLI wrapper around `reference/yog_ref.py`; covered by active unit tests | `tests/test_yog_cli.py:8` (4 tests: help, demo, custom allow, missing policy), `docs/ARCHITECTURE_CHEATSHEET.md:75,86` |
| `conftest.py` | 431 B | Adds `reference/` to `sys.path` for pytest across all test directories | Pytest root discovery |
| `pyproject.toml` | 400 B | Packages `yog-engine` (`reference/yog_ref.py`) | Packaging / build config |
| `CLAUDE.md`, `AGENTS.md` | — | Protected agent rules files | Protected paths (`CLAUDE.md`) |
| `LICENSE`, `NOTICE`, `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.dockerignore`, `.gitignore` | — | Standard repository metadata & config | Root repo hygiene |

---

## 3. Optional Follow-Up (Separate From This Proposal)

- `yog_cli.py` overlaps conceptually with `python -m yog_platform` and
  `reference/yog_ref.py`, but because `tests/test_yog_cli.py` tests it directly,
  removing or relocating it would require updating/migrating those tests and
  `docs/ARCHITECTURE_CHEATSHEET.md` in a separate owner-approved PR. It is
  **not** recommended for immediate deletion in P0-8.
- Untracked local files / package shadow (`yog/__init__.py`) noted in
  `docs/UPGRADE_ASSESSMENT.md` section 3.1 are **not** present in this clean
  worktree (`Test-Path yog/__init__.py` -> `False`). Owners should still check
  their local primary checkout for stray untracked files.
