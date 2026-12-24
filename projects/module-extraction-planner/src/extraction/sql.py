"""Which tables a PostgreSQL statement reads, writes and locks. Values are replaced by ? on the way."""
import re
from dataclasses import dataclass, field
from itertools import pairwise

TOKEN = re.compile(r"""
    (?P<comment>--[^\n]*|/\*.*?(?:\*/|\Z))
  | (?P<literal>\$(?P<tag>[A-Za-z_]*)\$.*?(?:\$(?P=tag)\$|\Z)
      | [Ee]'(?:[^'\\]|''|\\.)*(?:'|\Z)
      | [BbXxNn]?'(?:[^']|'')*(?:'|\Z)
      | \d\w*(?:\.\d\w*)?(?:[+-](?<=[eE][+-])\d+)?)
  | (?P<param>\$\d+)
  | (?P<quoted>"(?:[^"]|"")*(?:"|\Z))
  | (?P<word>[^\W\d][\w$]*)
  | (?P<space>\s+)
  | (?P<punct>.)
""", re.VERBOSE | re.DOTALL)

QUERY = {"SELECT", "WITH", "VALUES", "INSERT", "UPDATE", "DELETE", "TABLE", "MERGE"}
AFTER_TABLES = {"WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "OFFSET", "WINDOW", "UNION", "INTERSECT", "EXCEPT",
                "RETURNING", "FETCH", "FOR", "SELECT", "SET", "VALUES", "WHEN"}
NOT_AN_ALIAS = AFTER_TABLES | {"ON", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "CROSS", "NATURAL", "USING", "AS",
                               "DO", "DEFAULT", "TABLESAMPLE", "FROM"}
IGNORED = {"schema_migrations", "ar_internal_metadata"}


@dataclass
class Sql:
    text: str
    reads: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    locks: list[str] = field(default_factory=list)
    columns: dict[str, list[str]] = field(default_factory=dict)
    selected: dict[str, list[str]] = field(default_factory=dict)
    opaque: bool = False
    repeatable: bool = True

    @property
    def tables(self) -> set[str]:
        return {*self.reads, *self.writes, *self.locks}


@dataclass
class Level:
    """One pair of parentheses."""
    query: bool
    expect: str = ""
    in_tables: bool = False
    target: str = ""
    setting: bool = False
    reads: list[str] = field(default_factory=list)


def add(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


class Reader:
    def __init__(self, sql: str):
        self.tokens: list[tuple[str, str]] = []
        out = []
        for m in TOKEN.finditer(sql):
            kind = m.lastgroup or ""
            if m.group("literal") is not None:
                kind = "literal"
            if kind == "comment":
                continue
            out.append("?" if kind == "literal" else m.group())
            if kind != "space":
                self.tokens.append((kind, m.group()))
        self.sql = Sql(re.sub(r"\s+", " ", "".join(out)).strip(" ;"))
        self.aliases: dict[str, str] = {}
        self.ctes = self.find_ctes()

    def word(self, i: int) -> str:
        return self.tokens[i][1].upper() if 0 <= i < len(self.tokens) and self.tokens[i][0] == "word" else ""

    def punct(self, i: int) -> str:
        return self.tokens[i][1] if 0 <= i < len(self.tokens) and self.tokens[i][0] == "punct" else ""

    def name(self, i: int) -> str:
        if not 0 <= i < len(self.tokens):
            return ""
        kind, text = self.tokens[i]
        return text.lower() if kind == "word" else text.strip('"') if kind == "quoted" else ""

    def closing(self, i: int) -> int:
        depth = 0
        while i < len(self.tokens):
            depth += {"(": 1, ")": -1}.get(self.punct(i), 0)
            if depth == 0:
                return i
            i += 1
        return i

    def find_ctes(self) -> set[str]:
        """`name AS (SELECT` and `name (a, b) AS MATERIALIZED (SELECT` when the statement uses WITH."""
        names: set[str] = set()
        if not any(self.word(i) == "WITH" for i in range(len(self.tokens))):
            return names
        for i in range(len(self.tokens)):
            if self.word(i) != "AS":
                continue
            j = i + 1
            while self.word(j) in ("NOT", "MATERIALIZED"):
                j += 1
            if self.punct(j) == "(" and self.word(j + 1) in QUERY:
                k = i - 1
                if self.punct(k) == ")":
                    while k > 0 and self.punct(k) != "(":
                        k -= 1
                    k -= 1
                if self.name(k):
                    names.add(self.name(k))
        return names

    def table(self, i: int) -> tuple[str, int]:
        """The table name at i, and the position after it. Empty for a function, a CTE or a system table."""
        name, i = self.name(i), i + 1
        schema = ""
        while self.punct(i) == "." and self.name(i + 1):
            schema, name, i = name, self.name(i + 1), i + 2
        if schema in ("", "public"):
            if name in self.ctes or name in IGNORED or name.startswith("pg_"):
                return "", i
        elif schema in ("pg_catalog", "information_schema"):
            return "", i
        else:
            name = f"{schema}.{name}"
        return name, i

    def alias(self, table: str, i: int) -> int:
        self.aliases[table.split(".")[-1]] = table
        if self.word(i) == "AS":
            i += 1
        if self.name(i) and self.word(i) not in NOT_AN_ALIAS:
            self.aliases[self.name(i)] = table
            return i + 1
        return i

    def write_columns(self, table: str, columns: list[str]) -> None:
        for c in columns:
            add(self.sql.columns.setdefault(table, []), c)

    def read(self) -> Sql:
        sql, i = self.sql, 0
        levels = [Level(query=True)]
        if self.word(0) in ("CALL", "DO"):
            sql.opaque = True
            return sql
        while i < len(self.tokens):
            level, w, p = levels[-1], self.word(i), self.punct(i)
            if level.expect:
                i = self.expected(levels, i)
                continue
            if p == "(":
                levels.append(Level(query=self.word(i + 1) in QUERY))
            elif p == ")":
                if len(levels) > 1:
                    levels.pop()
            elif p == "," and level.in_tables:
                level.expect = "read"
            elif w and level.query:
                i = self.keyword(level, w, i)
                continue
            i += 1
        self.find_selected()
        sql.repeatable = self.can_repeat()
        return sql

    def can_repeat(self) -> bool:
        """Running it twice leaves the same rows as running it once."""
        words = [self.word(i) for i in range(len(self.tokens))]
        if "MERGE" in words or "COPY" in words[:1]:
            return False
        if "INSERT" in words and ("DO", "NOTHING") not in pairwise(words):
            return False
        for i, w in enumerate(words):
            if w != "SET":
                continue
            end = next((k for k in range(i + 1, len(words)) if words[k] in ("WHERE", "RETURNING")), len(words))
            if "SELECT" in words[i:end]:
                return False
            names = [self.name(k) for k in range(i + 1, end) if self.name(k)]
            changed = {self.name(k) for k in range(i + 1, end)
                       if self.punct(k + 1) == "=" and (words[k - 1] == "SET" or self.punct(k - 1) == ",")}
            if any(names.count(c) > 1 for c in changed):
                return False
        return True

    def expected(self, levels: list[Level], i: int) -> int:
        level, w = levels[-1], self.word(i)
        if w in ("ONLY", "LATERAL", "TABLE", "INTO"):
            return i + 1
        mode, level.expect = level.expect, ""
        if self.punct(i) == "(":
            if self.word(i + 1) in QUERY:
                levels.append(Level(query=True))
            else:
                levels.append(Level(query=True, expect=mode, in_tables=True))
            return i + 1
        if not self.name(i):
            return i
        table, i = self.table(i)
        if self.punct(i) == "(" and mode == "read":
            return self.closing(i) + 1
        if not table:
            return i + 1 if self.word(i) == "AS" else i
        if mode == "read":
            add(self.sql.reads, table)
            add(level.reads, table)
            return self.alias(table, i)
        add(self.sql.writes, table)
        level.target = table
        if mode == "truncate":
            level.expect = "truncate" if self.punct(i) == "," else ""
            return i + 1 if level.expect else i
        i = self.alias(table, i)
        if mode == "insert" and self.punct(i) == "(" and self.word(i + 1) not in QUERY:
            end = self.closing(i)
            self.write_columns(table, [self.name(k) for k in range(i, end) if self.name(k)])
            return end + 1
        return i

    def keyword(self, level: Level, w: str, i: int) -> int:
        before = self.word(i - 1)
        if w == "FOR" and self.word(i + 1) in ("UPDATE", "SHARE", "NO", "KEY"):
            return self.lock(level, i + 1)
        if w == "FROM" and before != "DISTINCT":
            level.in_tables, level.setting = True, False
            level.expect = "write" if before == "DELETE" else "read"
            level.in_tables = before != "DELETE"
        elif w == "JOIN":
            level.expect = "read"
        elif w == "USING" and self.punct(i + 1) != "(" and level.target:
            level.expect, level.in_tables = "read", True
        elif w == "INTO" and before in ("INSERT", "MERGE"):
            level.expect = "insert"
        elif w == "UPDATE" and before not in ("DO", "THEN"):
            level.expect = "write"
        elif w == "TRUNCATE":
            level.expect = "truncate"
        elif w == "COPY" and i == 0:
            level.expect = "write" if any(self.word(k) == "FROM" for k in range(1, len(self.tokens))) else "read"
        elif w in AFTER_TABLES:
            level.in_tables = False
            level.setting = w == "SET"
        elif level.setting and self.punct(i + 1) == "=" and (before == "SET" or self.punct(i - 1) == ","):
            self.write_columns(level.target, [self.name(i)] if level.target else [])
        return i + 1

    def lock(self, level: Level, i: int) -> int:
        level.in_tables = False
        while self.word(i) in ("NO", "KEY", "UPDATE", "SHARE"):
            i += 1
        named = []
        if self.word(i) == "OF":
            i += 1
            while self.name(i):
                named.append(self.aliases.get(self.name(i), self.name(i)))
                i += 1
                if self.punct(i) != ",":
                    break
                i += 1
        for table in named or level.reads:
            add(self.sql.locks, table)
        return i

    def find_selected(self) -> None:
        for i in range(len(self.tokens) - 2):
            if self.punct(i + 1) == "." and self.punct(i - 1) != "." and self.name(i + 2):
                table = self.aliases.get(self.name(i))
                if table and self.punct(i + 3) not in (".", "("):
                    add(self.sql.selected.setdefault(table, []), self.name(i + 2))


def split_statements(text: str) -> list[str]:
    """One message can carry several statements. Comments are dropped, and a ; inside a value does not count."""
    parts = [""]
    for m in TOKEN.finditer(text):
        if m.lastgroup == "comment":
            parts[-1] += " "
        elif m.group() == ";":
            parts.append("")
        else:
            parts[-1] += m.group()
    return [p.strip() for p in parts if p.strip()]


def read_sql(text: str) -> Sql:
    return Reader(text).read()
