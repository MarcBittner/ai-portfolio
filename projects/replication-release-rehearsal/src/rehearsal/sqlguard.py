"""Reads the visitor's SQL: splits it into statements and lets through only what a schema release needs."""

import re
from dataclasses import dataclass

MAX_BYTES = 20_000
MAX_STATEMENTS = 30

RELEASE = (
    "create table",
    "alter table",
    "drop table",
    "create index",
    "create unique index",
    "drop index",
    "insert into",
    "update",
    "delete from",
    "truncate",
    "comment on",
)
REPORTING = (*RELEASE, "create view", "create or replace view", "drop view")

# Anything that is followed by "(" must be here, or be the name of a table or column list.
CALLS = set(
    """
    varchar character char varying numeric decimal timestamp time timestamptz bit values in any all exists and
    or not as on by using when then else check key unique references default distinct where from select
    returning over filter union having set into is like between limit coalesce nullif now current_date
    current_timestamp date_trunc extract upper lower trim substr substring left right replace length
    char_length octet_length round abs ceil floor greatest least cast concat to_char to_date count sum min max
    avg gen_random_uuid table index include with identity always generated position
    """.split()  # noqa: SIM905
)
BANNED = {
    "partition",
    "inherits",
    "temp",
    "temporary",
    "unlogged",
    "owner",
    "trigger",
    "rule",
    "security",
    "recursive",
    "tablespace",
    "concurrently",
    "collate",
    "operator",
    "regclass",
    "regproc",
    "oid",
    "foreign_data",
}
TOKEN = re.compile(
    r"""(?P<space>\s+|--[^\n]*)|(?P<string>'(?:[^']|'')*')|(?P<name>"(?:[^"]|"")+"|[A-Za-z_][A-Za-z0-9_]*)"""
    r"""|(?P<number>\d[\d.]*(?:[eE]\d+)?)|(?P<end>;)|(?P<mark>[(),.=<>+\-*/%|:!\[\]~])"""
)


class Refused(ValueError):
    """SQL that the rehearsal does not run. The message is shown to the visitor."""


@dataclass
class Statement:
    n: int
    line: int
    sql: str


def split(text: str, allowed: tuple[str, ...], file: str) -> list[Statement]:
    if len(text.encode()) > MAX_BYTES:
        raise Refused(f"{file} is longer than {MAX_BYTES // 1000} KB.")
    if "\x00" in text:
        raise Refused(f"{file} contains a character that SQL does not allow.")
    out: list[Statement] = []
    tokens: list[tuple[str, str]] = []
    start = pos = 0

    def close(end: int) -> None:
        nonlocal tokens
        if tokens:
            line = text.count("\n", 0, start) + 1
            sql = text[start:end].strip()
            check(tokens, allowed, f"{file}, line {line}")
            out.append(Statement(len(out) + 1, line, sql))
        tokens = []

    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            line = text.count("\n", 0, pos) + 1
            raise Refused(f"{file}, line {line}: the rehearsal cannot read the text from {text[pos : pos + 12]!r}.")
        kind = m.lastgroup or ""
        if kind == "end":
            close(pos)
        elif kind != "space":
            if not tokens:
                start = pos
            tokens.append((kind, m.group()))
        pos = m.end()
    close(len(text))
    if len(out) > MAX_STATEMENTS:
        raise Refused(f"{file} has {len(out)} statements. The rehearsal takes up to {MAX_STATEMENTS}.")
    return out


def check(tokens: list[tuple[str, str]], allowed: tuple[str, ...], where: str) -> None:
    words = [t.lower() for k, t in tokens if k == "name"]
    head = " ".join(words[:4]) + " "
    if tokens[0][0] != "name" or not any(head.startswith(a + " ") for a in allowed):
        kinds = ", ".join(a.upper() for a in allowed)
        raise Refused(f"{where}: this kind of statement is not run here. It takes {kinds}.")
    for i, (kind, raw) in enumerate(tokens):
        if kind != "name":
            continue
        name = raw.lower().strip('"')
        before = [t.lower() for _, t in tokens[max(0, i - 2) : i]]
        if name.startswith(("pg_", "awsdms_", "information_schema")) or (raw[0] != '"' and name in BANNED):
            raise Refused(f"{where}: {raw} is not used here.")
        if raw.lower() in ("e", "u", "b", "x") and i + 1 < len(tokens) and tokens[i + 1][0] == "string":
            raise Refused(f"{where}: write text as plain 'text'.")
        called = i + 1 < len(tokens) and tokens[i + 1][1] == "("
        naming = before and before[-1] in ("table", "into", "references", "exists", "on", "view", "public", ".", "as")
        joined = before and before[-1] == "." and before[:1] != ["public"]
        if called and joined or called and not naming and (raw[0] == '"' or name not in CALLS):
            raise Refused(f"{where}: the function {raw} is not used here.")
