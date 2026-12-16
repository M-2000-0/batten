"""Zero-downtime rules over tokenized SQL statements.

Each rule yields at most one finding per statement and matches only word
tokens, so keywords in comments, strings or quoted identifiers never fire.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .tokenizer import Statement, Token, parse

RULE_IDS = (
    "alter-type",
    "set-not-null",
    "add-column-default",
    "create-index-not-concurrent",
    "drop-column",
    "rename-column",
)

_NOTE = re.compile(r"backfill|validat|not valid", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    rule: str
    line: int
    message: str
    expand_contract: str

    def to_dict(self) -> dict:
        return asdict(self)


def _finding(rule: str, line: int, message: str, expand_contract: str) -> list[Finding]:
    return [Finding(rule, line, message, expand_contract)]


def _alter_table(toks: list[Token]) -> bool:
    return len(toks) > 1 and toks[0].is_word("ALTER") and toks[1].is_word("TABLE")


def _alter_type(toks: list[Token]) -> list[Finding]:
    for i, tok in enumerate(toks):
        if not tok.is_word("ALTER"):
            continue
        j = i + 1 + (i + 1 < len(toks) and toks[i + 1].is_word("COLUMN"))
        if j + 1 >= len(toks) or toks[j].kind != "word":
            continue
        if toks[j + 1].is_word("TYPE"):
            at = j + 1
        elif [t.text.upper() for t in toks[j + 1 : j + 4]] == ["SET", "DATA", "TYPE"]:
            at = j + 3
        else:
            continue
        return _finding(
            "alter-type",
            toks[at].line,
            f"changing the type of {toks[j].text} rewrites the table under an "
            "ACCESS EXCLUSIVE lock",
            "Add a new column with the new type, backfill in batches, dual-write "
            "from the app, then drop the old column in a later migration.",
        )
    return []


def _set_not_null(st: Statement, toks: list[Token]) -> list[Finding]:
    for i in range(len(toks) - 2):
        if not (toks[i].is_word("SET") and toks[i + 1].is_word("NOT") and toks[i + 2].is_word("NULL")):
            continue
        if any(_NOTE.search(c) for c in st.comments):
            return []  # a backfill / validated-constraint note is present
        return _finding(
            "set-not-null",
            toks[i].line,
            "SET NOT NULL scans the table while holding an ACCESS EXCLUSIVE lock",
            "ADD CONSTRAINT ... CHECK (col IS NOT NULL) NOT VALID, VALIDATE "
            "CONSTRAINT, then SET NOT NULL once the constraint is validated.",
        )
    return []


def _add_column_default(toks: list[Token]) -> list[Finding]:
    for i in range(len(toks) - 2):
        if not toks[i].is_word("ADD"):
            continue
        j = i + 1 + (i + 1 < len(toks) and toks[i + 1].is_word("COLUMN"))
        if j >= len(toks) or toks[j].kind not in ("word", "quoted_ident"):
            continue
        depth = 0
        for k in range(j + 1, len(toks)):
            if toks[k].text == "(":
                depth += 1
            elif toks[k].text == ")":
                depth -= 1
            elif depth == 0 and toks[k].text == ",":
                break  # next ALTER TABLE action; its DEFAULT is not this column's
            elif depth == 0 and toks[k].is_word("DEFAULT"):
                return _finding(
                    "add-column-default",
                    toks[i].line,
                    f"ADD COLUMN {toks[j].text} ... DEFAULT rewrites the table on "
                    "PostgreSQL < 11",
                    "Add the column without a default, set the default for new rows, "
                    "then backfill existing rows in batches.",
                )
    return []


def _create_index(toks: list[Token]) -> list[Finding]:
    if not toks or not toks[0].is_word("CREATE"):
        return []
    j = 1 + (len(toks) > 1 and toks[1].is_word("UNIQUE"))
    if j >= len(toks) or not toks[j].is_word("INDEX"):
        return []
    if j + 1 < len(toks) and toks[j + 1].is_word("CONCURRENTLY"):
        return []
    return _finding(
        "create-index-not-concurrent",
        toks[0].line,
        "CREATE INDEX blocks writes on the table for the whole index build",
        "Use CREATE INDEX CONCURRENTLY in its own migration; it cannot run inside "
        "a transaction block, and a failed build leaves an INVALID index to drop.",
    )


def _drop_column(toks: list[Token]) -> list[Finding]:
    for i in range(len(toks) - 1):
        if not toks[i].is_word("DROP"):
            continue
        nxt = toks[i + 1]
        # PostgreSQL allows the COLUMN keyword to be omitted; skip the other
        # ALTER TABLE ... DROP forms, which do not touch a stored column.
        if nxt.is_word("COLUMN") or (
            nxt.kind in ("word", "quoted_ident")
            and not nxt.is_word("CONSTRAINT", "NOT", "DEFAULT", "EXPRESSION")
        ):
            return _finding(
                "drop-column",
                toks[i].line,
                "DROP COLUMN breaks the previous app version, which still reads or "
                "writes the column",
                "Remove all app reads/writes first, deploy that, wait one release, "
                "then drop the column in a later migration.",
            )
    return []


def _rename_column(toks: list[Token]) -> list[Finding]:
    for i in range(len(toks) - 1):
        if not toks[i].is_word("RENAME"):
            continue
        if toks[i + 1].is_word("TO", "CONSTRAINT"):
            continue  # table or constraint rename, not a column rename
        return _finding(
            "rename-column",
            toks[i].line,
            "RENAME COLUMN breaks running code that still uses the old name",
            "Add the new column, dual-write, backfill, switch reads to the new "
            "name, then drop the old column.",
        )
    return []


def check_statement(st: Statement) -> list[Finding]:
    toks = st.words
    if not toks:
        return []
    findings: list[Finding] = []
    if _alter_table(toks):
        findings += _alter_type(toks)
    findings += _set_not_null(st, toks)
    if _alter_table(toks):
        findings += _add_column_default(toks)
        findings += _drop_column(toks)
        findings += _rename_column(toks)
    findings += _create_index(toks)
    return findings


def lint(sql: str) -> list[Finding]:
    findings: list[Finding] = []
    for statement in parse(sql):
        findings.extend(check_statement(statement))
    return sorted(findings, key=lambda f: (f.line, f.rule))
