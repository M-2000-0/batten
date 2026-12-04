"""A small PostgreSQL-subset tokenizer: enough structure to lint migrations.

Comments, single-quoted strings, dollar-quoted strings and double-quoted
identifiers are single tokens, so no rule can see keywords hidden inside them.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass
from typing import Sequence

_WORD_START = frozenset(string.ascii_letters + "_")
_WORD_CHARS = frozenset(string.ascii_letters + string.digits + "_$")
_DOLLAR_TAG = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$")
_TWO_CHAR_PUNCT = frozenset(("::", "<=", ">=", "<>", "!=", "||", "->", "=>"))


@dataclass(frozen=True)
class Token:
    kind: str  # word | string | quoted_ident | number | punct | comment
    text: str
    line: int

    def is_word(self, *words: str) -> bool:
        return self.kind == "word" and self.text.upper() in words


@dataclass(frozen=True)
class Statement:
    tokens: list[Token]
    line: int  # line of the first non-comment token
    comments: tuple[str, ...] = ()

    @property
    def words(self) -> list[Token]:
        """Statement tokens with comments removed, for rule matching."""
        return [t for t in self.tokens if t.kind != "comment"]


def tokenize(sql: str) -> list[Token]:
    tokens: list[Token] = []
    i, line, n = 0, 1, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "\n":
            line += 1
            i += 1
        elif ch in " \t\r\f\v":
            i += 1
        elif sql.startswith("--", i):
            end = sql.find("\n", i)
            end = n if end < 0 else end
            tokens.append(Token("comment", sql[i:end], line))
            i = end
        elif sql.startswith("/*", i):
            start, start_line, depth = i, line, 1
            i += 2
            while i < n and depth:
                if sql.startswith("/*", i):
                    depth, i = depth + 1, i + 2
                elif sql.startswith("*/", i):
                    depth, i = depth - 1, i + 2
                else:
                    line += sql[i] == "\n"
                    i += 1
            tokens.append(Token("comment", sql[start:i], start_line))
        elif ch == "'":
            start, start_line = i, line
            backslashes = i > 0 and sql[i - 1] in "Ee" and (
                i < 2 or sql[i - 2] not in _WORD_CHARS
            )
            i += 1
            while i < n:
                c = sql[i]
                if c == "\\" and backslashes:
                    i += 2
                    continue
                if c == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                line += c == "\n"
                i += 1
            tokens.append(Token("string", sql[start:i], start_line))
        elif ch == '"':
            start, start_line = i, line
            i += 1
            while i < n:
                c = sql[i]
                if c == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                line += c == "\n"
                i += 1
            tokens.append(Token("quoted_ident", sql[start:i], start_line))
        elif ch == "$" and (tag := _DOLLAR_TAG.match(sql, i)):
            start, start_line = i, line
            end = sql.find(tag.group(0), tag.end())
            i = n if end < 0 else end + len(tag.group(0))
            line += sql.count("\n", start, i)
            tokens.append(Token("string", sql[start:i], start_line))
        elif ch in _WORD_START:
            start = i
            while i < n and sql[i] in _WORD_CHARS:
                i += 1
            tokens.append(Token("word", sql[start:i], line))
        elif ch.isdigit():
            start = i
            while i < n and (sql[i].isalnum() or sql[i] in "._"):
                i += 1
            tokens.append(Token("number", sql[start:i], line))
        elif sql[i : i + 2] in _TWO_CHAR_PUNCT:
            tokens.append(Token("punct", sql[i : i + 2], line))
            i += 2
        else:
            tokens.append(Token("punct", ch, line))
            i += 1
    return tokens


def split_statements(tokens: Sequence[Token]) -> list[Statement]:
    """Split on semicolons outside strings/comments; keep per-statement lines."""
    statements: list[Statement] = []
    current: list[Token] = []
    pending: list[Token] = []  # comments waiting for the next statement

    def flush() -> None:
        nonlocal current, pending
        words = [t for t in current if t.kind != "comment"]
        if words:
            comments = tuple(t.text for t in pending + current if t.kind == "comment")
            statements.append(Statement(current, words[0].line, comments))
        current, pending = [], []

    for tok in tokens:
        if tok.kind == "comment":
            (current if current else pending).append(tok)
        elif tok.kind == "punct" and tok.text == ";":
            flush()
        else:
            current.append(tok)
    flush()
    return statements


def parse(sql: str) -> list[Statement]:
    return split_statements(tokenize(sql))
