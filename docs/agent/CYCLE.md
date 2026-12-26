# Development cycle

## Per issue
| Stage | Who | Exit gate |
| --- | --- | --- |
| 1 Specify | lead | testable acceptance criteria, scope, test levels |
| 2 Design | architect | RFC approved by owner (new surface, language, ABI, security, dependency) |
| 3 Tests first | test-engineer | tests committed and shown failing |
| 4 Build | engineer | `verify quick` passes on a committed revision |
| 5 Review | reviewer, plus security-engineer for risky areas | no open blocker or major |
| 6 Verify | verifier | `verify full` + integrity pass; each criterion demonstrated |
| 7 Merge | **owner** | owner checks evidence and reads protected-path diffs |
| 8 Watch | lead | nightly CI green; otherwise revert first, then fix |

A REJECT returns to stage 4, and stages 5 and 6 run again from the start.

## Phases (move on only when the owner accepts the exit)
| Phase | Backlog | Exit |
| --- | --- | --- |
| 0 Foundation | U1 + setup issues | gate enforced on main; docs agree with code; L7 skeleton runs |
| 1 Safety and concurrency | U2, U5, U12 | unauthenticated admin rejected; no fail-open under overload; fuzz targets running |
| 2 Installable | U3, U4 | clean-machine install without compiler, proven in CI |
| 3 Enforcement | U6, U7, U8 | real IdP + two MCP servers end to end; no token leak |
| 4 State and operations | U9, U10, U13 | 3 replicas, fault and 24 h soak reports, zero fail-open |
| 5 Assurance | U11, U14, pilots | external findings closed; reproducible evaluations |
| 6 Parity | U15-U19 | Gate B in the assessment |

Gate A in the assessment is met only after phase 5. Its 90-day target is not a deadline here.

At each phase end: fresh-clone `verify full`, L7 run, security pass, docs audit, and a bug bash where two
subagents that wrote none of the code try to break it. Fix blockers before the next phase.

## Status report (end of every session, saved to `docs/agent/reports/YYYY-MM-DD.md`)
- Merged (PR, SHA)
- Awaiting owner review (PR, evidence file)
- In progress / BLOCKED (reason)
- NOT VERIFIED
- New bugs found
- Needed from you (exact action, why, what it blocks)
