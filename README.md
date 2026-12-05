# batten

[![CI](https://github.com/M-2000-0/batten/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M-2000-0/batten/actions/workflows/ci.yml)

A static analyzer for SQL migrations that flags operations which break zero-downtime deploys.

**The failure it prevents:** a migration that passes tests on an empty database, then takes an exclusive lock on a production table for four minutes — or renames a column that the previous app version still reads.

Python 3.12, standard library only. No database connection: it reads the migration file.

## Usage

```
python -m batten path/to/migration.sql          # human-readable findings
python -m batten path/to/migration.sql --json   # machine-readable
```

Exit codes: `0` clean, `1` at least one finding, `2` unreadable path. Every finding carries
the rule id, line number, why it hurts, and expand/contract guidance for the safe rewrite.

## What it checks

| Rule id | Fires on | Why it is unsafe |
| --- | --- | --- |
| `alter-type` | `ALTER TABLE ... ALTER COLUMN ... TYPE` | table rewrite under `ACCESS EXCLUSIVE` |
| `set-not-null` | `SET NOT NULL` without a backfill/validated note | full-table scan under `ACCESS EXCLUSIVE` |
| `add-column-default` | `ALTER TABLE ... ADD COLUMN ... DEFAULT` | table rewrite on PostgreSQL < 11 |
| `create-index-not-concurrent` | `CREATE INDEX` without `CONCURRENTLY` | blocks writes for the whole build |
| `drop-column` | `ALTER TABLE ... DROP COLUMN` | the previous app version still reads/writes it |
| `rename-column` | `ALTER TABLE ... RENAME COLUMN` | running code still uses the old name |

`SET NOT NULL` is treated as reviewed when the statement, or a comment directly above it,
mentions a backfill or a validated constraint (`NOT VALID` / `VALIDATE CONSTRAINT`).

## Design

- `batten/tokenizer.py` — hand-written tokenizer for a PostgreSQL subset.
  Single-quoted (with `''` escapes), dollar-quoted and double-quoted constructs and
  `--` / nested `/* */` comments each become a single token; statements split on
  semicolons outside those constructs, keeping per-statement line numbers. That is why a
  comment containing `DROP COLUMN` is silent.
- `batten/rules.py` — six rules over normalized statement tokens, at most one
  finding per rule per statement, findings sorted by line.
- `batten/cli.py` — argument parsing, text and JSON renderers, exit codes.

## Tests

```
python -m unittest discover -s tests -v
```

The corpus in `tests/corpus/` is golden-style: every `.sql` file has an expected
`{rule, line}` list in `tests/corpus/expected.json`. The suite covers a safe migration
(zero findings, exit 0), exactly one firing of each rule on its dedicated example with the
expected line, the same keywords inside comments and all string forms (silent), a mixed
multi-statement file reporting only the unsafe subset, and CLI exit codes plus `--json`
output.

Status: passing — 19 tests on CI ([run history](https://github.com/M-2000-0/batten/actions)).

## Limitations

- SQL subset only: PostgreSQL syntax as written in a migration file. There is no Prisma or
  other ORM front-end.
- Rule matching is syntactic. Dynamic SQL built with `EXECUTE`, table rewrites caused by
  other statement forms, and PostgreSQL 11+ constant defaults (which no longer rewrite)
  are not modelled.

---

Part of a ten-repo systems portfolio — [M-2000-0](https://github.com/M-2000-0). MIT licensed.
