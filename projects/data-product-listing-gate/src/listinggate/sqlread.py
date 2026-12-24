"""Reads Unity Catalog SQL into a model of what the metastore enforces.

A statement that is not understood stops the review: a skipped GRANT would be a leak nobody sees.
"""

import re
from dataclasses import dataclass, field

SQL_FILE = "unity_catalog.sql"
EVERYONE = "account users"

PRIVILEGES = {
    "catalog": {"USE CATALOG", "USE SCHEMA", "SELECT", "MODIFY", "ALL PRIVILEGES", "BROWSE", "MANAGE", "EXECUTE",
                "APPLY TAG", "CREATE SCHEMA", "CREATE TABLE", "CREATE FUNCTION", "CREATE VOLUME", "READ VOLUME",
                "WRITE VOLUME", "CREATE MODEL", "CREATE MATERIALIZED VIEW", "REFRESH", "EXTERNAL USE SCHEMA"},
    "table": {"SELECT", "MODIFY", "ALL PRIVILEGES", "BROWSE", "MANAGE", "APPLY TAG", "REFRESH"},
    "function": {"EXECUTE", "ALL PRIVILEGES", "MANAGE", "BROWSE"},
}
PRIVILEGES["schema"] = PRIVILEGES["catalog"] - {"USE CATALOG", "CREATE SCHEMA"}


class Unreadable(Exception):
    def __init__(self, file: str, line: int, message: str):
        super().__init__(f"{file} line {line}: {message}")
        self.file, self.line, self.message = file, line, message


@dataclass
class Token:
    kind: str  # word, quoted, string, number, op
    text: str
    line: int
    start: int
    end: int


@dataclass
class Column:
    name: str
    type: str
    tags: dict[str, str] = field(default_factory=dict)
    mask: str | None = None
    mask_line: int = 0


@dataclass
class ViewItem:
    name: str
    expr: tuple


@dataclass
class Table:
    name: str
    kind: str
    line: int
    columns: dict[str, Column]
    owner: str | None = None
    tags: dict[str, str] = field(default_factory=dict)
    source: str | None = None
    items: dict[str, ViewItem] = field(default_factory=dict)


@dataclass
class Function:
    name: str
    params: list[str]
    expr: tuple
    line: int


@dataclass
class Policy:
    name: str
    level: str
    on: str
    function: str
    to: list[str]
    exempt: list[str]
    when: tuple | None
    match: tuple
    line: int


TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<comment>--[^\n]*|/\*.*?\*/)|(?P<quoted>`[^`]*`)|(?P<string>'(?:[^']|'')*')"
    r"|(?P<number>\d+(?:\.\d+)?)|(?P<word>[A-Za-z_]\w*)|(?P<op><>|!=|<=|>=|\|\||::|[(),.;=<>*+\-/%\[\]:])",
    re.DOTALL,
)


def tokenize(text: str) -> list[Token]:
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            what = text[pos]
            why = "this quote is never closed" if what in "'`\"" else f"the character {what!r} is not expected here"
            raise Unreadable(SQL_FILE, line, why)
        kind, value = m.lastgroup, m.group()
        if kind not in ("space", "comment"):
            shown = value[1:-1] if kind in ("quoted", "string") else value
            out.append(Token(kind, shown.replace("''", "'") if kind == "string" else shown, line, pos, m.end()))
        line += value.count("\n")
        pos = m.end()
    return out


class Reader:
    """A cursor over the tokens of one statement."""

    def __init__(self, tokens: list[Token], text: str):
        self.tokens, self.text, self.i = tokens, text, 0

    @property
    def line(self) -> int:
        return self.tokens[min(self.i, len(self.tokens) - 1)].line

    def fail(self, message: str):
        raise Unreadable(SQL_FILE, self.line, message)

    def peek(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def next(self, what: str = "more text") -> Token:
        token = self.peek()
        if token is None:
            self.fail(f"the statement ends where {what} was expected")
        self.i += 1
        return token

    def at(self, *words: str) -> bool:
        part = self.tokens[self.i:self.i + len(words)]
        return len(part) == len(words) and all(
            t.kind in ("word", "op") and t.text.upper() == w for t, w in zip(part, words, strict=True))

    def take(self, *words: str) -> bool:
        if self.at(*words):
            self.i += len(words)
            return True
        return False

    def expect(self, *words: str) -> None:
        if not self.take(*words):
            token = self.peek()
            self.fail(f"expected {' '.join(words)}" + (f", found {token.text!r}" if token else ""))

    def end(self) -> None:
        token = self.peek()
        if token:
            self.fail(f"{token.text!r} is not understood here")

    def ident(self) -> str:
        token = self.next("a name")
        if token.kind not in ("word", "quoted") or not token.text:
            self.i -= 1
            self.fail(f"expected a name, found {token.text!r}")
        return token.text.lower()

    def principal(self) -> str:
        token = self.next("a group or user")
        if token.kind not in ("word", "quoted") or not token.text:
            self.i -= 1
            self.fail(f"expected a group or user, found {token.text!r}")
        return token.text

    def principals(self) -> list[str]:
        out = [self.principal()]
        while self.take(","):
            out.append(self.principal())
        return out

    def name(self, parts: int) -> str:
        found = [self.ident()]
        while self.take("."):
            found.append(self.ident())
        if len(found) != parts:
            shape = {1: "catalog", 2: "catalog.schema", 3: "catalog.schema.table"}[parts]
            self.fail(f"write the full name as {shape}; found {'.'.join(found)}")
        return ".".join(found)

    def string(self) -> str:
        token = self.next("a quoted value")
        if token.kind != "string":
            self.i -= 1
            self.fail(f"expected a value in single quotes, found {token.text!r}")
        return token.text

    def type(self) -> str:
        """A column type: a word, with anything in brackets kept as written."""
        start = self.next("a type")
        if start.kind != "word":
            self.fail(f"expected a type, found {start.text!r}")
        end, depth = start.end, 0
        while (token := self.peek()) and (depth or (token.text in ("(", "<") and token.kind == "op")):
            depth += {"(": 1, "<": 1, ")": -1, ">": -1}.get(token.text if token.kind == "op" else "", 0)
            end = token.end
            self.i += 1
        return self.text[start.start:end].upper()

    # Expressions: OR < AND < NOT < comparison < || + - < * / < primary

    def expr(self) -> tuple:
        left = self.and_()
        while self.take("OR"):
            left = ("or", left, self.and_())
        return left

    def and_(self) -> tuple:
        left = self.not_()
        while self.take("AND"):
            left = ("and", left, self.not_())
        return left

    def not_(self) -> tuple:
        return ("not", self.not_()) if self.take("NOT") else self.compare()

    def compare(self) -> tuple:
        left = self.sum()
        if self.take("IS"):
            self.take("NOT")
            self.expect("NULL")
            return ("test", left)
        negated = self.take("NOT")
        if self.take("LIKE"):
            return ("test", left, self.sum())
        if self.take("IN"):
            self.expect("(")
            options = [self.expr()]
            while self.take(","):
                options.append(self.expr())
            self.expect(")")
            found = ("in", left, options)
            return ("not", found) if negated else found
        if negated:
            self.fail("expected LIKE or IN after NOT")
        for op in ("=", "<>", "!=", "<=", ">=", "<", ">"):
            if self.take(op):
                right = self.sum()
                if op == "=":
                    return ("eq", left, right)
                return ("not", ("eq", left, right)) if op in ("<>", "!=") else ("test", left, right)
        return left

    def sum(self) -> tuple:
        left = self.product()
        while (op := self.peek()) and op.kind == "op" and op.text in ("||", "+", "-"):
            self.i += 1
            left = ("call", "concat" if op.text == "||" else "arithmetic", [left, self.product()])
        return left

    def product(self) -> tuple:
        left = self.primary()
        while (op := self.peek()) and op.kind == "op" and op.text in ("*", "/", "%"):
            self.i += 1
            left = ("call", "arithmetic", [left, self.primary()])
        return left

    def primary(self) -> tuple:
        value = self.atom()
        while self.take("::"):
            self.type()
        return value

    def atom(self) -> tuple:
        if self.take("("):
            inner = self.expr()
            self.expect(")")
            return inner
        if self.take("-"):
            return self.atom()
        if self.take("CASE"):
            subject = None if self.at("WHEN") else self.expr()
            branches = []
            while self.take("WHEN"):
                test = self.expr()
                self.expect("THEN")
                branches.append((("eq", subject, test) if subject else test, self.expr()))
            if not branches:
                self.fail("CASE needs at least one WHEN")
            other = self.expr() if self.take("ELSE") else ("null",)
            self.expect("END")
            return ("case", branches, other)
        token = self.next("a value")
        if token.kind == "string":
            return ("text", token.text)
        if token.kind == "number":
            return ("number", float(token.text))
        if token.kind == "op":
            self.i -= 1
            self.fail(f"{token.text!r} is not understood in an expression")
        word = token.text.upper()
        if token.kind == "word" and word in ("NULL", "TRUE", "FALSE"):
            return {"NULL": ("null",), "TRUE": ("bool", True), "FALSE": ("bool", False)}[word]
        if token.kind == "word" and self.take("("):
            if word == "CAST":
                inner = self.expr()
                self.expect("AS")
                self.type()
                self.expect(")")
                return inner
            args = []
            if not self.take(")"):
                args.append(self.expr())
                while self.take(","):
                    args.append(self.expr())
                self.expect(")")
            if word == "IF" and len(args) == 3:
                return ("case", [(args[0], args[1])], args[2])
            return ("call", token.text.lower(), args)
        name = token.text.lower()
        while self.take("."):
            name = self.ident()
        return ("column", name)


def columns_in(expr) -> set[str]:
    if isinstance(expr, tuple) and expr and expr[0] == "column":
        return {expr[1]}
    if isinstance(expr, tuple | list):
        return set().union(*(columns_in(e) for e in expr)) if expr else set()
    return set()


class Metastore:
    def __init__(self) -> None:
        self.tables: dict[str, Table] = {}
        self.functions: dict[str, Function] = {}
        self.policies: dict[tuple[str, str], Policy] = {}
        # (level, object, principal, privilege) -> line of the GRANT
        self.grants: dict[tuple[str, str, str, str], int] = {}
        self.owners: dict[tuple[str, str], tuple[str, int]] = {}
        self.tags: dict[tuple[str, str], dict[str, str]] = {}
        self.notes: list[str] = []

    def run(self, text: str, first_line: int = 1) -> None:
        tokens = tokenize(text)
        statement: list[Token] = []
        for token in [*tokens, None]:
            if token is not None:
                token.line += first_line - 1
            if token is None or (token.kind == "op" and token.text == ";"):
                if statement:
                    self.statement(Reader(statement, text))
                statement = []
            else:
                statement.append(token)

    # Lookups that stop with a line

    def table(self, r: Reader, name: str) -> Table:
        if name not in self.tables:
            r.fail(f"{name} is used here but no CREATE TABLE or CREATE VIEW for it comes before")
        return self.tables[name]

    def object(self, r: Reader, level: str) -> str:
        if level == "catalog":
            name = r.name(1)
            known = any(t.startswith(name + ".") for t in self.tables)
        elif level == "schema":
            name = r.name(2)
            known = any(t.startswith(name + ".") for t in [*self.tables, *self.functions])
        elif level == "function":
            name = r.name(3)
            known = name in self.functions
        else:
            name = r.name(3)
            known = name in self.tables
        if not known:
            r.fail(f"{level} {name} is used here but nothing before creates it")
        return name

    def level(self, r: Reader) -> str:
        for word in ("CATALOG", "SCHEMA", "FUNCTION", "TABLE", "VIEW"):
            if r.take(word):
                return "table" if word == "VIEW" else word.lower()
        return "table"

    def statement(self, r: Reader) -> None:
        line = r.line
        if r.take("CREATE"):
            replace = r.take("OR", "REPLACE")
            if r.take("TABLE"):
                self.create_table(r, line)
            elif r.take("VIEW"):
                self.create_view(r, line, replace)
            elif r.take("FUNCTION"):
                self.create_function(r, line, replace)
            elif r.take("POLICY"):
                self.create_policy(r, line, replace)
            elif r.at("SCHEMA") or r.at("CATALOG"):
                parts = 1 if r.next().text.upper() == "CATALOG" else 2
                r.take("IF", "NOT", "EXISTS")
                r.name(parts)
                r.end()
            else:
                r.fail(f"CREATE {r.next('an object type').text.upper()} is not supported")
        elif r.take("ALTER"):
            self.alter(r)
        elif r.take("GRANT"):
            self.grant(r, line, give=True)
        elif r.take("REVOKE"):
            self.grant(r, line, give=False)
        elif r.take("DROP", "POLICY"):
            name = r.ident()
            r.expect("ON")
            on = self.object(r, self.level(r))
            r.end()
            if self.policies.pop((on, name), None) is None:
                r.fail(f"there is no policy {name} on {on}")
        else:
            words = " ".join(t.text for t in r.tokens[:2]).upper()
            r.fail(f"{words} is not supported, and a skipped statement could hide a leak.")

    def create_table(self, r: Reader, line: int) -> None:
        r.take("IF", "NOT", "EXISTS")
        name = r.name(3)
        if name in self.tables:
            r.fail(f"{name} is created twice")
        r.expect("(")
        table = Table(name, "table", line, {})
        while True:
            column = Column(r.ident(), r.type())
            if column.name in table.columns:
                r.fail(f"column {column.name} is listed twice")
            table.columns[column.name] = column
            while not (r.at(",") or r.at(")")):
                if r.take("NOT", "NULL"):
                    continue
                if r.take("COMMENT"):
                    r.string()
                elif r.take("MASK"):
                    self.set_mask(r, column)
                else:
                    r.end()
                    r.fail("the column list is never closed")
            if r.take(")"):
                break
            r.expect(",")
        while r.peek():
            if r.take("USING"):
                r.ident()
            elif r.take("COMMENT"):
                r.string()
            else:
                r.end()
        self.tables[name] = table

    def create_view(self, r: Reader, line: int, replace: bool) -> None:
        name = r.name(3)
        if name in self.tables and not (replace and self.tables[name].kind == "view"):
            r.fail(f"{name} is created twice")
        names = []
        if r.take("("):
            names.append(r.ident())
            while r.take(","):
                names.append(r.ident())
            r.expect(")")
        r.expect("AS")
        r.expect("SELECT")
        items: list[tuple[str | None, tuple]] = []
        while True:
            if r.take("*"):
                items.append((None, ("star",)))
            else:
                expr = r.expr()
                alias = r.ident() if r.take("AS") else (expr[1] if expr[0] == "column" else None)
                if alias is None and not names:
                    r.fail("give this expression a name with AS")
                items.append((alias, expr))
            if not r.take(","):
                break
        r.expect("FROM")
        source = self.table(r, r.name(3))
        if source.name == name:
            r.fail("a view cannot read itself")
        if r.at("JOIN") or r.at("LEFT") or r.at("INNER") or r.at(",") or r.at("GROUP") or r.at("UNION"):
            r.fail(f"{r.next().text.upper()} in a view is not supported: a view here reads one table")
        if r.peek() and not r.at("WHERE"):
            r.take("AS")
            r.ident()
        if r.take("WHERE"):
            r.expr()
            self.notes.append(f"Line {line}: the WHERE of {name} limits rows. This review judges columns only.")
        r.end()
        flat: list[tuple[str | None, tuple]] = []
        for alias, expr in items:
            flat += [(c, ("column", c)) for c in source.columns] if expr == ("star",) else [(alias, expr)]
        if names and len(names) != len(flat):
            r.fail(f"the view names {len(names)} columns but selects {len(flat)}")
        view = Table(name, "view", line, {}, source=source.name)
        for i, (alias, expr) in enumerate(flat):
            column = names[i] if names else alias
            for used in columns_in(expr):
                if used not in source.columns:
                    r.fail(f"{source.name} has no column {used}")
            if column in view.columns:
                r.fail(f"column {column} is listed twice")
            view.columns[column] = Column(column, "VIEW")
            view.items[column] = ViewItem(column, expr)
        if name in self.tables:
            view.owner = self.tables[name].owner
        self.tables[name] = view

    def create_function(self, r: Reader, line: int, replace: bool) -> None:
        r.take("IF", "NOT", "EXISTS")
        name = r.name(3)
        if name in self.functions and not replace:
            r.fail(f"{name} is created twice")
        r.expect("(")
        params = []
        while not r.take(")"):
            params.append(r.ident())
            r.type()
            if not r.at(")"):
                r.expect(",")
        if r.take("RETURNS"):
            r.type()
        if r.take("COMMENT"):
            r.string()
        r.expect("RETURN")
        expr = r.expr()
        r.end()
        for used in columns_in(expr):
            if used not in params:
                r.fail(f"{used} is not a parameter of {name}")
        self.functions[name] = Function(name, params, expr, line)

    def create_policy(self, r: Reader, line: int, replace: bool) -> None:
        name = r.ident()
        r.expect("ON")
        level = self.level(r)
        on = self.object(r, level)
        if r.take("COMMENT"):
            r.string()
        if r.take("ROW", "FILTER"):
            self.notes.append(f"Line {line}: row filter policy {name} limits rows. This review judges columns only.")
            return
        r.expect("COLUMN", "MASK")
        function = r.name(3)
        if function not in self.functions:
            r.fail(f"mask function {function} is not created before this line")
        if len(self.functions[function].params) != 1:
            r.fail("a mask function with more than one parameter is not supported")
        r.expect("TO")
        to = r.principals()
        exempt = r.principals() if r.take("EXCEPT") else []
        r.expect("FOR", "TABLES")
        when = self.tag_expr(r, r.expr()) if r.take("WHEN") else None
        r.expect("MATCH", "COLUMNS")
        match = self.tag_expr(r, r.expr())
        r.expect("AS")
        alias = r.ident()
        r.expect("ON", "COLUMN")
        if r.ident() != alias:
            r.fail(f"ON COLUMN must name {alias}: one MATCH COLUMNS alias is supported")
        r.end()
        if (on, name) in self.policies and not replace:
            r.fail(f"policy {name} on {on} is created twice")
        self.policies[(on, name)] = Policy(name, level, on, function, to, exempt, when, match, line)

    def tag_expr(self, r: Reader, expr: tuple) -> tuple:
        kind = expr[0]
        if kind in ("and", "or"):
            return (kind, self.tag_expr(r, expr[1]), self.tag_expr(r, expr[2]))
        if kind == "not":
            return ("not", self.tag_expr(r, expr[1]))
        if kind == "bool":
            return expr
        if kind == "call" and all(a[0] == "text" for a in expr[2]):
            call = expr[1].replace("_", "")
            if (call, len(expr[2])) in (("hastag", 1), ("hastagvalue", 2)):
                return ("tag", *(a[1].lower() for a in expr[2]))
        r.fail("a policy may only test has_tag('key') and has_tag_value('key', 'value') here")

    def set_mask(self, r: Reader, column: Column) -> None:
        line = r.line
        function = r.name(3)
        if function not in self.functions:
            r.fail(f"mask function {function} is not created before this line")
        if r.at("USING") or len(self.functions[function].params) != 1:
            r.fail("a mask function with more than one parameter is not supported")
        column.mask, column.mask_line = function, line

    def read_tags(self, r: Reader) -> dict[str, str]:
        r.expect("(")
        tags = {}
        while True:
            key = r.string().lower()
            tags[key] = r.string().lower() if r.take("=") else ""
            if r.take(")"):
                return tags
            r.expect(",")

    def change_tags(self, r: Reader, tags: dict[str, str]) -> bool:
        if r.take("SET", "TAGS"):
            tags.update(self.read_tags(r))
        elif r.take("UNSET", "TAGS"):
            for key in self.read_tags(r):
                tags.pop(key, None)
        else:
            return False
        return True

    def alter(self, r: Reader) -> None:
        level = self.level(r)
        line = r.line
        name = self.object(r, level)
        if r.take("SET", "OWNER", "TO") or r.take("OWNER", "TO"):
            owner = r.principal()
            if level == "table":
                self.tables[name].owner = owner
            self.owners[(level, name)] = (owner, line)
        elif self.change_tags(r, self.tables[name].tags if level == "table" else self.tags.setdefault((level, name), {})):
            pass
        elif level == "table" and r.take("ALTER", "COLUMN"):
            column_name = r.ident()
            if column_name not in self.tables[name].columns:
                r.fail(f"{name} has no column {column_name}")
            column = self.tables[name].columns[column_name]
            if r.at("SET", "MASK") and self.tables[name].kind == "view":
                r.fail("a mask cannot be set on a view: set it on the table below")
            if r.take("SET", "MASK"):
                self.set_mask(r, column)
            elif r.take("DROP", "MASK"):
                column.mask = None
            elif not self.change_tags(r, column.tags):
                r.fail("only SET MASK, DROP MASK, SET TAGS and UNSET TAGS are supported on a column")
        elif level == "table" and (r.take("SET", "ROW", "FILTER") or r.take("DROP", "ROW", "FILTER")):
            self.notes.append(f"Line {line}: the row filter on {name} limits rows. This review judges columns only.")
            return
        else:
            words = " ".join(t.text for t in r.tokens[:2]).upper()
            r.fail(f"this change is not supported on {words}")
        r.end()

    def grant(self, r: Reader, line: int, give: bool) -> None:
        privileges = []
        while True:
            words = [r.next("a privilege").text.upper()]
            while r.peek() and not (r.at(",") or r.at("ON")):
                words.append(r.next().text.upper())
            privileges.append(" ".join(words))
            if not r.take(","):
                break
        r.expect("ON")
        level = self.level(r)
        name = self.object(r, level)
        r.expect("TO" if give else "FROM")
        principals = r.principals()
        r.end()
        for privilege in privileges:
            if privilege not in PRIVILEGES[level]:
                r.fail(f"{privilege} is not a privilege on a {level}")
            for principal in principals:
                key = (level, name, principal, privilege)
                if give:
                    self.grants.setdefault(key, line)
                elif self.grants.pop(key, None) is None:
                    self.notes.append(f"Line {line}: REVOKE {privilege} ON {level.upper()} {name} FROM {principal} "
                                      "changed nothing. That privilege was never granted there.")


def read_sql(text: str) -> Metastore:
    ms = Metastore()
    ms.run(text)
    return ms
