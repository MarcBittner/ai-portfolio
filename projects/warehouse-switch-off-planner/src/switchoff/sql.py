"""Finds what a T-SQL statement reads and writes, and which constructs will not carry over as they are.

It is a scanner, not a full parser: it follows the keywords that introduce a table. When a statement builds SQL
as text at run time, or does not end cleanly, it says so instead of guessing.
"""
import re
from dataclasses import dataclass, field

TOKEN = re.compile(r"""
    (?P<space>\s+) | (?P<line>--[^\n]*) | (?P<block>/\*) | (?P<text>N?'(?:[^']|'')*') | (?P<bracket>\[(?:[^\]]|\]\])*\])
  | (?P<quoted>"(?:[^"]|"")*") | (?P<word>[@\#]*[^\W\d][\w@\#$]*|@@\w+) | (?P<number>\d[\w.]*) | (?P<other>.)""", re.X | re.S | re.I)

# Words that end a list of tables, so that a later comma does not start a new one.
CLAUSE = set("where group order having union except intersect select set when on join inner left right full cross outer into "
             "values option for with using output go begin end if while insert update delete merge exec execute create drop "
             "truncate declare return else pivot unpivot".split())
NOT_ALIAS = CLAUSE | {"as", "tablesample", "from", "apply", "matched"}

# Working days to rebuild one construct by hand: planning figures, shown in the app.
CONSTRUCTS = {
    "nolock": 0.0, "top": 0.05, "isnull": 0.05, "getdate": 0.05, "convert_style": 0.25, "temp_table": 0.25, "merge": 0.25,
    "apply": 0.5, "pivot": 0.5, "for_xml": 0.5, "loop": 1.0, "cursor": 2.0, "dynamic_sql": 2.0, "other_server": 2.0}


@dataclass
class Scan:
    reads: set[str] = field(default_factory=set)
    writes: set[str] = field(default_factory=set)
    calls: set[str] = field(default_factory=set)
    constructs: set[str] = field(default_factory=set)
    blind: bool = False


@dataclass(frozen=True)
class Token:
    kind: str
    value: str


def _tokens(text: str) -> tuple[list[Token], bool]:
    out, at, broken = [], 0, False
    while at < len(text):
        m = TOKEN.match(text, at)
        kind, value, at = m.lastgroup, m.group(), m.end()
        if kind == "block":
            depth = 1
            while depth:
                n = re.compile(r"/\*|\*/").search(text, at)
                if not n:
                    return out, True
                depth += 1 if n.group() == "/*" else -1
                at = n.end()
        elif kind == "bracket":
            out.append(Token("name", value[1:-1].replace("]]", "]").lower()))
        elif kind == "quoted":
            out.append(Token("name", value[1:-1].replace('""', '"').lower()))
        elif kind in ("word", "number", "text"):
            out.append(Token(kind, value.lower() if kind == "word" else value))
        elif kind == "other":
            broken = broken or value in "'\"["
            out.append(Token("other", value))
    return out, broken


class _Reader:
    def __init__(self, text: str):
        self.t, self.broken = _tokens(text)
        self.out = Scan(blind=self.broken)
        self.ctes = self._ctes()
        self.temp = False

    def word(self, i: int) -> str:
        return self.t[i].value if 0 <= i < len(self.t) and self.t[i].kind in ("word", "other") else ""

    def _ctes(self) -> set[str]:
        """Names given to a query by WITH name AS ( and , name AS (."""
        found = set()
        for i, tok in enumerate(self.t):
            if tok.kind not in ("word", "name") or self.word(i - 1) not in ("with", ","):
                continue
            j = i + 1
            if self.word(j) == "(":
                j = self.close(j) + 1
            if self.word(j) == "as" and self.word(j + 1) == "(" and self.word(j + 2) in ("select", "with", "("):
                found.add(tok.value)
        return found

    def close(self, i: int) -> int:
        depth = 0
        while i < len(self.t):
            depth += {"(": 1, ")": -1}.get(self.word(i), 0)
            if depth == 0:
                return i
            i += 1
        return i

    def name(self, i: int) -> tuple[list[str], int]:
        """A dotted name starting at i, and the place after it."""
        parts = []
        while i < len(self.t) and self.t[i].kind in ("word", "name"):
            parts.append(self.t[i].value)
            i += 1
            if self.word(i) != ".":
                break
            i += 1
            while self.word(i) == ".":  # erp..orders leaves the schema out
                parts.append("dbo")
                i += 1
        return parts, i

    def full(self, parts: list[str]) -> str | None:
        """schema.table, or None for something that lives only inside this job."""
        if len(parts) == 4:
            self.out.constructs.add("other_server")
        last = parts[-1]
        if last.startswith("#"):
            self.out.constructs.add("temp_table")
            return None
        if last.startswith("@") or (len(parts) == 1 and last in self.ctes):
            return None
        return ".".join(["dbo", *parts][-2:])

    def tables(self, i: int) -> dict[str, str | None]:
        """The table after FROM or JOIN, and the ones after commas in an old-style list; {alias or name: table}."""
        found: dict[str, str | None] = {}
        while True:
            if self.word(i) == "(":
                i, table, parts = self.close(i) + 1, None, []
            else:
                parts, j = self.name(i)
                if not parts:
                    return found
                if self.word(j) == "(" and self.word(j - 1) != "with":  # a function, not a table
                    i, table = self.close(j) + 1, None
                else:
                    i, table = j, self.full(parts)
            if self.word(i) == "as":
                i += 1
            alias = parts[-1] if parts else ""
            if i < len(self.t) and self.t[i].kind in ("word", "name") and not (
                    self.t[i].kind == "word" and self.t[i].value in NOT_ALIAS):
                alias = self.t[i].value
                i += 1
            if self.word(i) == "(":  # column names of a derived table
                i = self.close(i) + 1
            if self.word(i) == "with" and self.word(i + 1) == "(":
                i = self.close(i + 1) + 1
            found[alias] = table
            if table:
                found.setdefault(table, table)
            if self.word(i) != ",":
                return found
            i += 1

    def statements(self) -> list[tuple[int, int]]:
        """Rough bounds: aliases in one statement must not be mistaken for tables in the next."""
        cuts, depth = [0], 0
        for i in range(len(self.t)):
            w = self.word(i)
            depth += {"(": 1, ")": -1}.get(w, 0)
            if depth == 0 and w in (";", "go"):
                cuts.append(i + 1)
            elif depth == 0 and w in ("update", "delete", "truncate", "merge", "insert") and self.word(i - 1) not in ("then", "for", ","):
                cuts.append(i)
        return list(zip(cuts, [*cuts[1:], len(self.t)], strict=True))

    def run(self) -> Scan:
        for a, b in self.statements():
            self.statement(a, b)
        self.look()
        if "dynamic_sql" in self.out.constructs:
            self.out.blind = True
        return self.out

    def statement(self, a: int, b: int) -> None:
        aliases: dict[str, str | None] = {}
        targets: list[list[str]] = []
        for i in range(a, b):
            w, before = self.word(i), self.word(i - 1)
            if w in ("from", "join") or (w == "using" and any(self.word(k) == "merge" for k in range(a, i))):
                if w == "from" and before in ("distinct", "next", "prior", "first", "last", "delete"):
                    if before == "delete":
                        targets.append(self.name(i + 1)[0])
                    continue
                aliases |= self.tables(i + 1)
            elif w in ("insert", "merge", "update", "delete") and before not in ("then", "for", ","):
                j = i + 1
                if self.word(j) == "top" and self.word(j + 1) == "(":
                    j = self.close(j + 1) + 1
                if self.word(j) in ("into", "overwrite"):
                    j += 1
                if self.word(j) not in ("from", "statistics"):
                    targets.append(self.name(j)[0])
            elif w == "into" and before not in ("insert", "merge") and not self.fetching(a, i):
                targets.append(self.name(i + 1)[0])
            elif w == "truncate" and self.word(i + 1) == "table":
                targets.append(self.name(i + 2)[0])
            elif w == "view" and self.word(a) != "drop":
                targets.append(self.name(i + 1)[0])
        for parts in filter(None, targets):
            if len(parts) == 1 and parts[0] in aliases:
                table = aliases[parts[0]]
                # The target of UPDATE m ... FROM mart.m m is named in FROM, and is not a source.
                self.out.reads |= {t for t in aliases.values() if t and t != table}
                aliases = {}
            else:
                table = self.full(parts)
            if table:
                self.out.writes.add(table)
        self.out.reads |= {t for t in aliases.values() if t}

    def fetching(self, a: int, i: int) -> bool:
        return any(self.word(k) == "fetch" for k in range(max(a, i - 6), i))

    def look(self) -> None:
        add = self.out.constructs.add
        for i in range(len(self.t)):
            w, after = self.word(i), self.word(i + 1)
            if w in ("exec", "execute") and self.word(i - 1) not in ("with", "grant", "as"):
                if after == "(":
                    add("dynamic_sql")
                    continue
                parts, j = self.name(i + 1)
                if parts and parts[0].startswith("@") and self.word(j) == "=":
                    parts, j = self.name(j + 1)
                if not parts or parts[-1] == "sp_executesql" or parts[-1].startswith("@"):
                    add("dynamic_sql")
                else:
                    self.out.calls.add(parts[-1])
            elif w in ("nolock", "merge") and (w == "nolock" or self.word(i - 1) not in ("inner", "left", "right", "full")):
                add(w)
            elif w == "top" and self.word(i - 1) in ("select", "distinct", "delete", "update", "insert"):
                add("top")
            elif w in ("isnull", "getdate") and after == "(":
                add(w)
            elif w == "convert" and after == "(" and self.arguments(i + 1) == 3:
                add("convert_style")
            elif w == "apply" and self.word(i - 1) in ("cross", "outer"):
                add("apply")
            elif w in ("pivot", "unpivot") and after == "(":
                add("pivot")
            elif w == "for" and after == "xml":
                add("for_xml")
            elif w == "cursor":
                add("cursor")
            elif w == "while":
                add("loop")
            elif w in ("openquery", "openrowset", "opendatasource"):
                add("other_server")
                self.out.blind = True

    def arguments(self, i: int) -> int:
        end, depth, n = self.close(i), 0, 1
        for k in range(i, end):
            depth += {"(": 1, ")": -1}.get(self.word(k), 0)
            n += depth == 1 and self.word(k) == ","
        return n


def scan(text: str) -> Scan:
    return _Reader(text).run()
