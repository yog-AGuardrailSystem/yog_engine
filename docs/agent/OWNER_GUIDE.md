# Owner guide: setup and checking progress

Instructions alone cannot stop an agent from faking progress. These controls can, and only you can set them.

## Setup, before the first agent writes anything
1. Copy the kit into the repo yourself, read the diff, add `evidence/` and `.claude/worktrees/` to
   `.gitignore`, and commit it to `main` before turning on protection (`gate` needs its scripts on the base
   branch, so it fails on a PR that introduces them).
2. Protect `main`: pull request required, code-owner review required, dismiss stale approvals, require
   status checks `gate` and all `ci` jobs, require up to date, no force-push, no bypass (admins included).
3. CODEOWNERS: set yourself (a human account) as owner of `*`, `.github/`, `tools/gates/`, `.claude/`,
   `CLAUDE.md`, `tests/`, `yog/tests/`, `abi/`.
4. Give agents a separate bot account with write (not admin) access, and a fine-grained token limited to
   this repo: contents, issues, pull requests. **No Workflows or Administration permission.** Never let
   an agent run with your own `gh` login.
5. Test the controls: open a PR that deletes one test. `gate` must fail and merge must be blocked.
6. Keep a private acceptance test set in a repo the agents cannot read (20+ allow/deny/approval cases and
   attacks). Run it yourself at each milestone. Do not paste failures verbatim; describe the behaviour.

## Each PR (10 minutes)
- `gate` green on the exact head SHA; evidence artifact present.
- Read every REVIEW and protected-path line, and the test diff before the source diff.
- Reviewer and verifier verdicts exist and list what they ran.
- Run one acceptance criterion yourself.

## Each week
- Fresh clone: `python tools/gates/verify.py full`.
- Compare the status report with merged PRs; count closed and reopened bugs.
- Break something on purpose (flip a comparison in a scratch branch); tests must catch it.
- Check nightly fuzz and soak runs actually executed.

## Limits
Hooks and permission rules can be bypassed through the shell. AI review is not independent assurance.
A passing gate shows the tests pass, not that they are sufficient.

## Kickoff prompt
> Read CLAUDE.md and docs/agent/. You are the lead. Verify the baseline (P0-1), create the Phase 0 issues,
> and show me the plan and everything you need from me. Do not change product code until I approve.
