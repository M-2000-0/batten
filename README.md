# batten

[![CI](https://github.com/M-2000-0/batten/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M-2000-0/batten/actions/workflows/ci.yml)

Point batten at a PostgreSQL migration file and it tells you, before the deploy runs,
which statements will take a heavy lock or break the app version that is still serving
traffic. It reads the file as text — no database connection, no driver, no
configuration; the whole tool is standard-library Python.

## Scope (30-second read)

| | |
|---|---|
| **Guarantees** | Syntactic detection of a small, named set of risky PostgreSQL migration shapes (6 rules), with line numbers, rule IDs, and expand/contract guidance. Keywords inside strings/comments/quoted identifiers are ignored by the tokenizer. |
| **Assumes** | PostgreSQL `.sql` migration files written as plain SQL. The file is the source of truth for the check; rule matches are based on statement shape, not runtime database state. |
| **Non-goals** | Not a database simulator or migration planner. No ORM front-ends, no dynamic SQL (`EXECUTE`) analysis, no guarantee that a "safe" file is operationally safe, and no proof that a mentioned backfill/validation actually ran. PostgreSQL 11+ constant-default rewrite behavior is not modeled (`add-column-default` is intentionally conservative). |

## The problem, concretely

A migration can look harmless and still hold an `ACCESS EXCLUSIVE` lock on a large
production table for minutes, or rename a column the previous release is still reading.
Neither shows up in a test suite that runs against an empty local database, and both
tend to surface as an incident during the release window. batten keeps a short,
deliberately opinionated list of the statement shapes behind that class of accident and
reports the exact line.

## Use it

```
python -m batten path/to/migration.sql          # human-readable
python -m batten path/to/migration.sql --json   # machine-readable
```

A clean file prints nothing and exits `0`; a file with at least one finding prints the
findings and exits `1`; an unreadable path exits `2`. That makes it easy to drop into a
pre-deploy step:

```
python -m batten db/migrations/0042_add_index.sql || exit 1
```

Each finding carries the rule id, the line number, a one-line reason, and an
expand/contract rewrite that avoids the lock.

Once installed the same entry point is exposed as `batten`:

```
batten path/to/migration.sql
```

## What it flags

| Rule id | Fires on | Why it's risky |
| --- | --- | --- |
| `alter-type` | `ALTER TABLE ... ALTER COLUMN ... TYPE` (either spelling) | full rewrite under `ACCESS EXCLUSIVE` |
| `set-not-null` | `SET NOT NULL` with no backfill/validation note nearby | full-table scan under `ACCESS EXCLUSIVE` |
| `add-column-default` | `ALTER TABLE ... ADD COLUMN ... DEFAULT` | table rewrite on PostgreSQL before 11 |
| `create-index-not-concurrent` | `CREATE INDEX` without `CONCURRENTLY` | blocks writes for the whole build |
| `drop-column` | `ALTER TABLE ... DROP [COLUMN] ...` | the live app version still reads/writes it |
| `rename-column` | `ALTER TABLE ... RENAME [COLUMN] ...` | running code still uses the old name |

`set-not-null` is treated as already reviewed when the statement, or a comment around
it, mentions a backfill or a validated constraint (`NOT VALID`, `VALIDATE CONSTRAINT`).
Everything else in a migration is ignored, so the output stays short enough to read.

## Why keywords in comments never trip it

batten does not grep for keywords. It runs a small tokenizer over the file first, so
single-quoted strings (`''` escapes and `E'...'` backslash escapes), dollar-quoted
bodies (`$$...$$` and `$tag$...$tag$`), double-quoted identifiers, `--` line comments,
and nested `/* ... */` block comments each collapse into a single token. Statements are
then split on semicolons that fall outside those constructs, with the line number
carried per statement. The practical upshot: a `DROP COLUMN` written inside a comment, a
string, or a quoted identifier is invisible to the rules.

## Tests

```
python -m unittest discover -s tests -v
```

`tests/corpus/` is a small golden corpus: every `.sql` file has its expected
`{rule, line}` list recorded in `tests/corpus/expected.json`. The suite checks one
dedicated example per rule, a fully safe migration, the safe rewrites that must stay
silent, keywords buried in each string/comment form, a mixed multi-statement file, and
the CLI's text/JSON output and exit codes.

Status: 30 tests, passing on Python 3.12.

Proof artifacts: [CI runs](https://github.com/M-2000-0/batten/actions/workflows/ci.yml) · [golden corpus](https://github.com/M-2000-0/batten/tree/main/tests/corpus) · [tests](https://github.com/M-2000-0/batten/tree/main/tests) · [src](https://github.com/M-2000-0/batten/tree/main/batten).

## Limitations

- It understands PostgreSQL migrations as written in a `.sql` file. There is no ORM or
  migration-tool front-end, and other SQL dialects are out of scope.
- The rules are syntactic. Dynamic SQL assembled with `EXECUTE`, table rewrites caused by
  statement forms not listed above, and PostgreSQL 11+ constant defaults (which no longer
  rewrite the table) are not modelled — `add-column-default` is intentionally
  conservative.
- "A comment mentions a backfill" is a text match, not a check that the backfill actually
  ran first.

## License

MIT — see [`LICENSE`](LICENSE).
