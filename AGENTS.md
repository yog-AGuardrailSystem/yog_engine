# For any coding agent (not only Claude Code)

Read `CLAUDE.md` and follow it completely. Tools that have no subagents must still keep the roles
separate: use a fresh session with no shared history for review and for verification, with the matching
file in `.claude/agents/` as its instructions.
