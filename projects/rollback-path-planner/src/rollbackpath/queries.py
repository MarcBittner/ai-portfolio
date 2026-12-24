"""Checks one SELECT, INSERT, UPDATE or DELETE against a schema, with MySQL's own error codes."""
from dataclasses import dataclass, field

from .schema import Column, Schema, Table, value_problem
from .sqltext import NotRead, SqlError, Statement, Token, closing, literal, split


def words(text: str) -> frozenset[str]:
    return frozenset(text.split())


# Reserved words that can stand inside an expression, so they are never columns unless quoted.
KEYWORDS = words("""
AND OR NOT XOR IS NULL TRUE FALSE IN LIKE RLIKE REGEXP BETWEEN CASE WHEN THEN ELSE END EXISTS DISTINCT ALL ANY
SOME BINARY DIV MOD ASC DESC INTERVAL SEPARATOR AS BY ORDER PARTITION DEFAULT VALUES LEADING TRAILING BOTH FROM
CURRENT_TIMESTAMP CURRENT_DATE CURRENT_TIME CURRENT_USER UTC_TIMESTAMP LOCALTIME LOCALTIMESTAMP ESCAPE OVER
SELECT GROUP WHERE USING ROW ROWS RANGE
""")
UNITS = words("""
MICROSECOND SECOND MINUTE HOUR DAY WEEK MONTH QUARTER YEAR DAY_HOUR DAY_MINUTE DAY_SECOND HOUR_MINUTE
HOUR_SECOND MINUTE_SECOND YEAR_MONTH
""")
FRAME = {"UNBOUNDED", "PRECEDING", "FOLLOWING", "CURRENT"}
SEARCH_MODE = {"BOOLEAN", "MODE", "NATURAL", "LANGUAGE", "WITH", "QUERY", "EXPANSION"}
CLAUSES = ["FROM", "WHERE", "GROUP", "HAVING", "WINDOW", "ORDER", "LIMIT", "FOR", "LOCK", "INTO"]
JOIN_WORDS = {"INNER", "LEFT", "RIGHT", "CROSS", "NATURAL", "JOIN", "STRAIGHT_JOIN", "OUTER"}
AFTER_TABLE = JOIN_WORDS | {"ON", "USING", "USE", "FORCE", "IGNORE", "SET", "WHERE", "PARTITION"}


@dataclass
class Problem:
    code: int
    message: str
    level: str = "error"  # "silent": MySQL accepts it and stores something else
    column: str = ""
    tables: list[str] = field(default_factory=list)


@dataclass
class Source:
    alias: str
    columns: set[str] | None  # None when the columns cannot be known
    table: str = ""


@dataclass
class Scope:
    sources: list[Source] = field(default_factory=list)
    shared: set[str] = field(default_factory=set)  # columns joined with USING
    aliases: set[str] = field(default_factory=set)
    parent: "Scope | None" = None


@dataclass
class Write:
    """One column written by a statement. No value means it comes from a parameter or an expression."""
    table: str
    column: str
    value: Token | None


def check(s: Statement, schema: Schema, strict: bool = True) -> list[Problem]:
    return Checker(schema, strict).run(s)


def writes(s: Statement, schema: Schema) -> list[Write]:
    checker = Checker(schema, True)
    checker.run(s)
    return checker.writes


class Checker:
    def __init__(self, schema: Schema, strict: bool):
        self.schema, self.strict = schema, strict
        self.found: list[Problem] = []
        self.values: list[Problem] = []  # MySQL resolves every name before it looks at a value
        self.writes: list[Write] = []

    def run(self, s: Statement) -> list[Problem]:
        if s.unreadable:
            raise NotRead(s.unreadable)
        t = s.tokens
        try:
            if t[0].word("SELECT") or t[0].op("("):
                self.query(t, None)
            elif t[0].word("INSERT", "REPLACE"):
                self.insert(t)
            elif t[0].word("UPDATE"):
                self.update(t)
            elif t[0].word("DELETE"):
                self.delete(t)
            else:
                raise NotRead(f"{t[0].text.upper()} is not read by this tool")
        except SqlError as e:
            self.found.append(Problem(e.code, e.message))
        except IndexError:
            raise NotRead("the statement ends too early") from None
        return self.found + self.values

    # Names

    def error(self, code: int, message: str, column: str = "", tables: list[str] | None = None) -> None:
        if not any(p.message == message for p in self.found):
            self.found.append(Problem(code, message, column=column, tables=tables or []))

    def resolve(self, name: str, scope: Scope | None, clause: str) -> None:
        low, at, seen = name.lower(), scope, []
        while at:
            here = [s for s in at.sources if s.columns is not None and low in s.columns]
            if low in at.aliases:
                return
            if len(here) > 1 and low not in at.shared:
                return self.error(1052, f"Column '{name}' in {clause} is ambiguous", name, [s.table for s in here])
            if here:
                return
            if any(s.columns is None for s in at.sources):
                raise NotRead(f"cannot tell where column {name} comes from")
            seen += [s.table for s in at.sources if s.table]
            at = at.parent
        self.error(1054, f"Unknown column '{name}' in '{clause}'", name, seen)

    def resolve_in(self, owner: str, name: str, scope: Scope | None, clause: str) -> None:
        at = scope
        while at:
            for s in at.sources:
                if s.alias == owner:
                    if s.columns is not None and name != "*" and name.lower() not in s.columns:
                        self.error(1054, f"Unknown column '{owner}.{name}' in '{clause}'", name, [s.table])
                    return
            at = at.parent
        self.error(1054, f"Unknown column '{owner}.{name}' in '{clause}'", name)

    # Expressions

    def expression(self, t: list[Token], scope: Scope | None, clause: str, extra: frozenset = frozenset()) -> None:
        i, interval = 0, False
        while i < len(t):
            tok = t[i]
            after = t[i + 1] if i + 1 < len(t) else None
            if tok.op("(") and after and after.word("SELECT", "WITH"):
                end = closing(t, i)
                self.query(t[i + 1:end], scope)
                i = end + 1
            elif tok.name is None:
                i += 1
            elif after and after.op("("):
                i = self.call(t, i, scope, clause)
            elif after and after.op("."):
                parts = [tok]
                while i + 2 < len(t) and t[i + 1].op("."):
                    parts.append(t[i + 2])
                    i += 2
                self.resolve_in(parts[-2].text, parts[-1].text, scope, clause)
                i += 1
            elif tok.word("INTERVAL"):
                interval = True
                i += 1
            elif interval and tok.kind == "id" and tok.text.upper() in UNITS:
                interval = False
                i += 1
            elif tok.word("COLLATE"):
                i += 2
            elif tok.kind == "id" and (tok.text.upper() in KEYWORDS or tok.text.upper() in extra
                                       or (tok.text.startswith("_") and after and after.kind == "str")):
                i += 1
            else:
                self.resolve(tok.text, scope, clause)
                i += 1

    def call(self, t: list[Token], i: int, scope: Scope | None, clause: str) -> int:
        """A name followed by a bracket. Returns the index after it."""
        tok, end = t[i], closing(t, i + 1)
        inside = t[i + 2:end]
        if tok.word("OVER"):
            order = next((k for k, x in enumerate(inside) if x.word("ORDER")), len(inside))
            self.expression(inside[:order], scope, "window partition by", frozenset(FRAME))
            self.expression(inside[order:], scope, "window order by", frozenset(FRAME))
        elif tok.word("AGAINST"):
            self.expression(inside, scope, clause, frozenset(SEARCH_MODE))
        elif tok.word("CAST"):
            cut = max((k for k, x in enumerate(inside) if x.word("AS")), default=len(inside))
            self.expression(inside[:cut], scope, clause)
        elif tok.word("CONVERT"):
            cut = next((k for k, x in enumerate(inside) if x.word("USING")), None)
            self.expression(inside[:cut] if cut is not None else split(inside)[0], scope, clause)
        elif tok.word("EXTRACT"):
            cut = next((k for k, x in enumerate(inside) if x.word("FROM")), 0)
            self.expression(inside[cut + 1:], scope, clause)
        elif tok.word("TIMESTAMPDIFF", "TIMESTAMPADD"):
            for part in split(inside)[1:]:
                self.expression(part, scope, clause)
        elif inside and inside[0].word("SELECT", "WITH"):
            self.query(inside, scope)
        else:
            self.expression(inside, scope, clause)
        return end + 1

    # SELECT

    def query(self, t: list[Token], parent: Scope | None) -> list[str] | None:
        """Checks a SELECT or a UNION and returns the names of its columns, or None if unknown."""
        names: list[str] | None = None
        depth, start, parts = 0, 0, []
        for i, tok in enumerate(t):
            depth += tok.op("(") - tok.op(")")
            if depth == 0 and tok.word("UNION", "EXCEPT", "INTERSECT"):
                parts.append(t[start:i])
                start = i + 1
        parts.append(t[start:])
        for k, part in enumerate(parts):
            while part and part[0].word("ALL", "DISTINCT"):
                part = part[1:]
            while part and part[0].op("(") and closing(part, 0) == len(part) - 1:
                part = part[1:-1]
            got = self.select(part, parent)
            names = got if k == 0 else names
        return names

    def select(self, t: list[Token], parent: Scope | None) -> list[str] | None:
        if not t or not t[0].word("SELECT"):
            raise NotRead("only plain SELECT statements are read (no WITH or VALUES)")
        clauses = self.clauses(t[1:], CLAUSES)
        for unread in ("WINDOW", "INTO"):
            if unread in clauses:
                raise NotRead(f"SELECT with {unread} is not read by this tool")
        scope = Scope(parent=parent)
        joins = self.sources(clauses.get("FROM", []), scope)
        listed = clauses[""]
        while listed and listed[0].word("DISTINCT", "ALL", "SQL_CALC_FOUND_ROWS", "SQL_NO_CACHE", "STRAIGHT_JOIN",
                                        "HIGH_PRIORITY"):
            listed = listed[1:]
        names: list[str] | None = []
        aliases: set[str] = set()
        for item in split(listed):
            body, alias = self.item(item)
            star = bool(body) and body[-1].op("*") and (len(body) == 1 or body[-2].op("."))
            if star:
                if len(body) > 1:
                    self.resolve_in(body[-3].text, "*", scope, "field list")
                names = None if names is None else self.star(names, body, scope)
                continue
            self.expression(body, scope, "field list")
            if not alias and body and body[-1].name and (len(body) == 1 or body[-2].op(".")):
                alias = body[-1].text
            if names is not None:
                names.append(alias or "")
            if alias:
                aliases.add(alias.lower())
        for on in joins:
            self.expression(on, scope, "on clause")
        self.expression(clauses.get("WHERE", []), scope, "where clause")
        scope.aliases = aliases
        self.expression(clauses.get("GROUP", []), scope, "group statement")
        self.expression(clauses.get("HAVING", []), scope, "having clause")
        self.expression(clauses.get("ORDER", []), scope, "order clause")
        return names

    @staticmethod
    def star(names: list[str], body: list[Token], scope: Scope) -> list[str] | None:
        for s in scope.sources:
            if len(body) == 1 or s.alias == body[-3].text:
                if s.columns is None:
                    return None
                names = names + sorted(s.columns)
        return names

    @staticmethod
    def clauses(t: list[Token], words: list[str]) -> dict[str, list[Token]]:
        out: dict[str, list[Token]] = {"": []}
        now, depth = "", 0
        for tok in t:
            depth += tok.op("(") - tok.op(")")
            if depth == 0 and tok.word(*words) and tok.text.upper() not in out:
                now = tok.text.upper()
                out[now] = []
            else:
                out[now].append(tok)
        return out

    @staticmethod
    def item(t: list[Token]) -> tuple[list[Token], str]:
        """Splits 'expression AS alias', with or without the AS."""
        if not t:
            raise NotRead("an empty item in the SELECT list")
        if len(t) > 2 and t[-2].word("AS"):
            return t[:-2], literal(t[-1]) if t[-1].kind == "str" else t[-1].text
        if len(t) > 1 and t[-1].name and not t[-1].word("END", "NULL", "TRUE", "FALSE"):
            before = t[-2]
            if before.op(")") or before.kind in ("num", "str", "param", "quoted") or before.word("END", "NULL") or (
                    before.kind == "id" and before.text.upper() not in KEYWORDS):
                return t[:-1], t[-1].text
        return t, ""

    def sources(self, t: list[Token], scope: Scope) -> list[list[Token]]:
        """Reads the tables of a FROM clause into the scope and returns the ON conditions."""
        conditions: list[list[Token]] = []
        i = 0
        while i < len(t):
            tok = t[i]
            if tok.op(","):
                i += 1
            elif tok.word("NATURAL"):
                raise NotRead("NATURAL JOIN is not read by this tool")
            elif tok.word(*JOIN_WORDS):
                i += 1
            elif tok.word("ON"):
                end, depth = i + 1, 0
                while end < len(t) and not (depth == 0 and (t[end].op(",") or (
                        t[end].word(*JOIN_WORDS) and not (end + 1 < len(t) and t[end + 1].op("("))))):
                    depth += t[end].op("(") - t[end].op(")")
                    end += 1
                conditions.append(t[i + 1:end])
                i = end
            elif tok.word("USING"):
                end = closing(t, i + 1)
                for part in split(t[i + 2:end]):
                    low = part[0].text.lower()
                    for s in scope.sources[-2:]:
                        if s.columns is not None and low not in s.columns:
                            self.error(1054, f"Unknown column '{part[0].text}' in 'from clause'", low, [s.table])
                    scope.shared.add(low)
                i = end + 1
            elif tok.word("USE", "FORCE", "IGNORE"):
                while not t[i].op("("):
                    i += 1
                i = closing(t, i) + 1
            elif tok.op("("):
                end = closing(t, i)
                if not t[i + 1].word("SELECT"):
                    raise NotRead("a bracketed join is not read by this tool")
                names = self.query(t[i + 1:end], scope.parent)
                i, alias = self.alias(t, end + 1)
                scope.sources.append(Source(alias, None if names is None else {n.lower() for n in names}))
            elif tok.name:
                name = tok.text
                i += 1
                if i < len(t) and t[i].op("."):
                    name = t[i + 1].text
                    i += 2
                table = self.schema.table(name)
                i, alias = self.alias(t, i)
                scope.sources.append(Source(alias or name, {c.name.lower() for c in table.columns}, name))
            else:
                raise NotRead(f"cannot read '{tok.text}' in the list of tables")
        return conditions

    @staticmethod
    def alias(t: list[Token], i: int) -> tuple[int, str]:
        if i < len(t) and t[i].word("AS"):
            return i + 2, t[i + 1].text
        if i < len(t) and t[i].name and not t[i].word(*AFTER_TABLE):
            return i + 1, t[i].text
        return i, ""

    # INSERT, UPDATE, DELETE

    def value(self, table: Table, col: Column, t: list[Token], ignore: bool, one_row: bool) -> None:
        only = t[0] if len(t) == 1 else None
        self.writes.append(Write(table.name, col.name, only if only and only.kind != "param" else None))
        soft = "silent" if ignore or not self.strict else "error"
        if col.generated:
            if not (only and only.word("DEFAULT")):
                self.values.append(Problem(3105, f"The value specified for generated column '{col.name}' in table "
                                                 f"'{table.name}' is not allowed.", "error", col.name, [table.name]))
        elif only is None:
            return
        elif only.word("NULL") and not col.nullable and not col.auto:
            level = "error" if one_row and not ignore else soft
            self.values.append(Problem(1048, f"Column '{col.name}' cannot be null", level, col.name, [table.name]))
        elif only.word("DEFAULT") and col.needs_value:
            self.missing(table, col, soft)
        elif bad := value_problem(col, only):
            self.values.append(Problem(*bad, soft, col.name, [table.name]))

    def missing(self, table: Table, col: Column, level: str) -> None:
        self.values.append(
            Problem(1364, f"Field '{col.name}' doesn't have a default value", level, col.name, [table.name]))

    def assignments(self, t: list[Token], scope: Scope, clause: str,
                    targets: Scope | None = None) -> list[tuple[Table, Column, list[Token]]]:
        """Columns on the left may only name the tables being written; the right side sees every source."""
        out, targets = [], targets or scope
        for part in split(t):
            at = next((k for k, x in enumerate(part) if x.op("=") or x.op(":=")), None)
            if not at or not part[at - 1].name:
                raise NotRead("cannot read an assignment after SET")
            target, name = part[:at], part[at - 1].text
            count = len(self.found)
            self.expression(target, targets, clause)
            self.expression(part[at + 1:], scope, clause)
            if len(self.found) > count:
                continue
            owner = target[-3].text if len(target) > 1 else None
            for s in targets.sources:
                if s.table and (owner in (None, s.alias)) and name.lower() in (s.columns or ()):
                    table = self.schema.table(s.table)
                    out.append((table, table.get(name), part[at + 1:]))
                    break
        return out

    def insert(self, t: list[Token]) -> None:
        i, ignore = 1, False
        while t[i].word("LOW_PRIORITY", "DELAYED", "HIGH_PRIORITY", "IGNORE", "INTO"):
            ignore = ignore or t[i].word("IGNORE")
            i += 1
        name = t[i].text
        i += 1
        if i < len(t) and t[i].op("."):
            name = t[i + 1].text
            i += 2
        table = self.schema.table(name)
        source = Source(name, {c.name.lower() for c in table.columns}, name)
        scope = Scope([source])
        soft = "silent" if ignore or not self.strict else "error"

        body, update = t[i:], []
        depth = 0
        for k, tok in enumerate(body):
            depth += tok.op("(") - tok.op(")")
            if depth == 0 and tok.word("ON") and k + 1 < len(body) and body[k + 1].word("DUPLICATE"):
                body, update = body[:k], body[k + 4:]
                break

        columns, listed = list(table.columns), False
        if body and body[0].op("(") and not (len(body) > 1 and body[1].word("SELECT")):
            end = closing(body, 0)
            listed, columns = True, []
            for part in split(body[1:end]):
                if not part:
                    continue
                col = table.get(part[-1].text)
                if not col:
                    self.error(1054, f"Unknown column '{part[-1].text}' in 'field list'", part[-1].text, [name])
                elif col in columns:
                    self.error(1110, f"Column '{col.name}' specified twice", col.name, [name])
                else:
                    columns.append(col)
            body = body[end + 1:]
        if self.found:
            return
        if not body:
            raise NotRead("INSERT without values")

        given = columns
        if body[0].word("SET"):
            pairs = self.assignments(body[1:], scope, "field list")
            given = [col for _, col, _ in pairs]
            for _, col, value in pairs:
                self.value(table, col, value, ignore, True)
        elif body[0].word("VALUES", "VALUE"):
            rows, k = [], 1
            while k < len(body) and not body[k].word("AS"):
                if body[k].op("("):
                    end = closing(body, k)
                    inside = body[k + 1:end]
                    rows.append(split(inside) if inside else [])
                    k = end
                k += 1
            if k < len(body):
                row_name = body[k + 1].text
                cols = {c.name.lower() for c in columns}
                if k + 2 < len(body) and body[k + 2].op("("):
                    cols = {p[0].text.lower() for p in split(body[k + 3:closing(body, k + 2)])}
                scope.sources.append(Source(row_name, cols))
            if any(len(row) != len(columns) and not (not row and not listed) for row in rows):
                return self.error(1136, "Column count doesn't match value count at row 1", tables=[name])
            for row in rows:
                if not row:
                    given = []
                for col, value in zip(columns, row, strict=False):
                    self.expression(value, Scope([source]), "field list")
                    self.value(table, col, value, ignore, len(rows) == 1)
        else:
            names = self.query(body, None)
            if names is not None and len(names) != len(columns):
                return self.error(1136, "Column count doesn't match value count at row 1", tables=[name])
            self.writes += [Write(name, c.name, None) for c in columns]
        refused, self.values = self.values, []
        for col in table.columns:
            if col.needs_value and col not in given:
                self.missing(table, col, soft)
        self.values += refused  # the server notices a missing column before it looks at the values
        for owner, col, value in self.assignments(update, scope, "field list", Scope([source])) if update else []:
            if not (len(value) > 1 and value[0].word("VALUES")):
                self.value(owner, col, value, ignore, False)

    def update(self, t: list[Token]) -> None:
        i = 1
        ignore = False
        while t[i].word("LOW_PRIORITY", "IGNORE"):
            ignore = ignore or t[i].word("IGNORE")
            i += 1
        clauses = self.clauses(t[i:], ["SET", "WHERE", "ORDER", "LIMIT"])
        if "SET" not in clauses:
            raise NotRead("UPDATE without SET")
        scope = Scope()
        for on in self.sources(clauses[""], scope):
            self.expression(on, scope, "on clause")
        for table, col, value in self.assignments(clauses["SET"], scope, "field list"):
            self.value(table, col, value, ignore, False)
        self.expression(clauses.get("WHERE", []), scope, "where clause")
        self.expression(clauses.get("ORDER", []), scope, "order clause")

    def delete(self, t: list[Token]) -> None:
        clauses = self.clauses(t[1:], ["FROM", "USING", "WHERE", "ORDER", "LIMIT"])
        scope = Scope()
        for on in self.sources(clauses["USING"] if "USING" in clauses else clauses.get("FROM", []), scope):
            self.expression(on, scope, "on clause")
        self.expression(clauses.get("WHERE", []), scope, "where clause")
        self.expression(clauses.get("ORDER", []), scope, "order clause")
