# Golden tests for the fact extractors

The JSON files in this directory are the **extractor contract**. They define the
exact facts `extract_sql` and `extract_shell` must emit for a given input.

> **Ownership rule:** golden files are written and reviewed by the leads
> (Vas/Viz). Extractor authors (Ma: SQL, Te: shell) must **not** edit them.
> If a golden case looks wrong, open a GitHub issue describing the input and
> the facts you expected instead.

Why so strict: extractor output becomes YOG **request context**, and context is
authorization data (`docs/SECURITY.md` §2). A fact that leaks model-controlled
text can grant a capability. The goldens therefore pin the one behaviour that
matters most: **untrusted text can never become an attacker-chosen fact.**

## The contract

Implement exactly these files and names:

| Owner | File | Exports |
| --- | --- | --- |
| Ma | `integrations/extractors/sql/extract_sql.py` | `extract_sql(text, id="q1")`, optional `to_context(facts)` |
| Te | `integrations/extractors/shell/extract_shell.py` | `extract_shell(text, id="c1")`, optional `to_context(facts)` |

- Both functions return a **list of strings**; each string is exactly one fact:
  `fact <predicate>(<term>, ...)`.
- `to_context(facts)` returns the facts joined with `"; "` (ready for
  `yog_check(..., context=...)`).
- **Never raise, never return an empty list.** Any problem → the single fact
  `<ns>_parsed(<id>, false)`.
- Pure and deterministic: no I/O, no network, no `eval`/`exec`, no randomness.
  Same input → same facts in the same order, every call.

## Term encoding (both extractors)

How to turn a raw value (table name, path, token) into a YOG term:

1. Matches `[a-z][a-z0-9_]*` → emit **bare**, lowercased: `drop`, `users`.
2. Otherwise printable ASCII with no `"`, `\`, `;` or newline → emit as a
   **quoted string**: `"-rf"`, `"/etc/passwd"`, `"http://x"`.
3. Anything else → **omit the value entirely** and set `<ns>_unsafe_chars`
   to `true`. **Never try to escape.** A dropped value must not appear in any
   fact.
4. Booleans are the bare constants `true` / `false`, and are **always
   emitted** — absence must never imply safety. Indexes are integers, 1-based.

## Limits (both extractors)

Checked first, before any parsing:

- input longer than **8192 bytes** → `<ns>_parsed(<id>, false)` only;
- more than **256 facts** would be emitted → `<ns>_parsed(<id>, false)` only.

## Canonical emission order

Comparison with the goldens is **exact list equality**, so order matters.

SQL:

```text
sql_parsed, sql_unsafe_chars, sql_statement_count,
for each statement i (ascending):
    sql_statement(i, type), sql_table(i, name)*, sql_has_where(i, bool)
sql_has_comment
```

Shell:

```text
sh_parsed, sh_unsafe_chars,
for each segment i (ascending):
    sh_command(i, cmd), sh_flag(i, f)*, sh_arg(i, a)*,
    sh_sudo(i, bool), sh_writes_to(i, path)*
sh_has_pipe, sh_has_redirect, sh_dynamic
```

`*` = zero or more, in order of appearance. When `parsed` is `false`, that one
fact is the entire output.

## SQL extraction rules (Ma)

1. **Limits** (above) → `sql_parsed(id, false)`.
2. **Strip comments** left to right, respecting quote state: `-- ...` to end of
   line and `/* ... */` (may span lines). A `--` or `/*` inside a quoted string
   is **not** a comment. An unterminated `/*` → `sql_parsed(id, false)`.
   If any comment text was removed → `sql_has_comment(id, true)`.
3. **Split into statements** on every `;` that is outside single or double
   quotes. Trim each segment; drop empty ones. If no non-empty segment remains
   → `sql_parsed(id, false)`.
4. **Classify each segment:** its first token must be a bare identifier
   (`[A-Za-z_][A-Za-z0-9_]*`). If it is not (quote, digit, punctuation) →
   `sql_parsed(id, false)`. The statement type is the lowercased keyword if it
   is one of `select insert update delete drop truncate alter create grant`,
   otherwise `other`. **Unknown statements are `other`, never `select`.**
5. **Tables:** inside a segment, whenever a trigger keyword — `from`, `join`,
   `into`, `update`, `table`, `truncate` (case-insensitive) — is followed by a
   bare identifier or a double-quoted string, that token is a table name.
   Emit in appearance order, deduplicated, after term encoding.
6. **`sql_has_where`:** the segment contains the token `where`
   (case-insensitive) → `true`, else `false`. Always emitted per statement.
7. **`sql_unsafe_chars`:** `true` if any emitted value was dropped by term
   encoding, else `false`. Always emitted when `parsed` is `true`.

## Shell extraction rules (Te)

1. **Limits** (above) → `sh_parsed(id, false)`.
2. **Split into segments** left to right, outside single/double quotes, on the
   operators `||`, `&&`, `|`, `;` (two-character operators first). `>` and
   `>>` are **not** segment boundaries. Trim segments; an **empty segment is a
   parse failure** → `sh_parsed(id, false)`.
3. **Tokenize** each segment with `shlex.split(segment, posix=True)`.
   A `ValueError` (e.g. unbalanced quote) → `sh_parsed(id, false)`.
   Shell commands are case-sensitive: **do not lowercase** shell tokens.
4. **`sh_sudo`:** the segment's first token is exactly `sudo` → drop that
   token and emit `true`, else `false`. Always emitted per segment.
5. **`sh_command`:** the first non-flag token of the segment (after a dropped
   `sudo`).
6. Remaining tokens: starting with `-` → `sh_flag`; otherwise `sh_arg` —
   except redirect targets: when a token is `>`, the next token that is not
   `>` is a `sh_writes_to` target (handles `>>` as two `>` tokens) and is
   **not** an arg. (`2>`-style fd redirects are approximated as `>`; keep
   golden inputs away from that edge.)
7. **`sh_has_pipe`:** any `|` outside quotes in the whole input.
   **`sh_has_redirect`:** any `>` outside quotes. Always emitted.
8. **`sh_dynamic` — the real command cannot be known statically.** `true` if
   the raw input contains `$(` or a backtick, or any token starts with `$`
   (`$VAR`, `${...}`), or any token contains `*` or `?`, or the command token
   is `eval`. Else `false`. Always emitted. Policy must deny dynamic commands.

## How to run

```sh
python -m pytest tests/golden -q        # CI form
python tests/golden/test_golden.py      # standalone, human-readable output
```

While the extractor module does not exist yet, its tests report **skipped** —
that is expected and keeps CI green from day one. The
`test_golden_files_are_well_formed` tests always run: they validate the golden
files themselves.

When `yogc` is built (Release build or on `PATH`), an extra test writes every
extracted fact into a `.yog` policy and runs `yogc validate` — proof that the
emitted facts are syntactically valid YOG.

## Acceptance for an extractor PR

1. `python -m pytest tests/golden -q` — all cases of your extractor pass.
2. Paste that output into the PR description (the PR template requires it).
3. Do not modify anything under `tests/golden/` in the PR.
