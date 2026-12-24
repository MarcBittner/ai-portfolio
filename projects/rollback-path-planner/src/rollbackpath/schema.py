"""A MySQL schema that takes DDL the way the server would, errors and cost included."""
import copy
from dataclasses import dataclass, field

from .sqltext import NotRead, SqlError, Statement, Token, closing, literal, split, statements

COST = {"NONE": 0, "INSTANT": 1, "INPLACE": 2, "COPY": 3}
NO_LITERAL_DEFAULT = {"text", "tinytext", "mediumtext", "longtext", "blob", "tinyblob", "mediumblob", "longblob",
                      "json", "geometry", "point"}
ALIASES = {"integer": "int", "bool": "tinyint", "boolean": "tinyint", "dec": "decimal", "numeric": "decimal",
           "character": "char"}
IGNORED = {"SET", "LOCK", "UNLOCK", "USE", "START", "BEGIN", "COMMIT", "ANALYZE"}
DML = {"SELECT", "INSERT", "REPLACE", "UPDATE", "DELETE"}
BYTES_PER_CHARACTER = 4  # utf8mb4


@dataclass
class Column:
    name: str
    type: str
    args: list[str] = field(default_factory=list)
    unsigned: bool = False
    nullable: bool = True
    default: str | None = None
    auto: bool = False
    generated: str = ""
    virtual: bool = True

    @property
    def needs_value(self) -> bool:
        """True when an INSERT that leaves the column out gets error 1364."""
        return not (self.nullable or self.default is not None or self.auto or self.generated or self.type == "enum")

    @property
    def type_sql(self) -> str:
        if self.type in ("enum", "set"):
            inner = ",".join("'" + a.replace("'", "''") + "'" for a in self.args)
        else:
            inner = ",".join(self.args)
        return self.type.upper() + (f"({inner})" if inner else "") + (" UNSIGNED" if self.unsigned else "")

    def sql(self) -> str:
        text = f"{self.type_sql} {'NULL' if self.nullable else 'NOT NULL'}"
        return text + (f" DEFAULT {self.default}" if self.default is not None else "")

    @property
    def shape(self) -> tuple:
        return self.type, tuple(self.args), self.unsigned


@dataclass
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)
    indexes: dict[str, tuple[bool, list[str]]] = field(default_factory=dict)
    foreign: dict[str, tuple[list[str], str]] = field(default_factory=dict)

    def get(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name.lower() == name.lower()), None)

    def keyed(self, column: str) -> bool:
        low = column.lower()
        return any(low in map(str.lower, cols) for _, cols in self.indexes.values())

    def unique_on(self, column: str) -> bool:
        low = column.lower()
        return any(u and low in map(str.lower, cols) for u, cols in self.indexes.values())

    def foreign_on(self, column: str) -> bool:
        return any(column.lower() in map(str.lower, cols) for cols, _ in self.foreign.values())


@dataclass
class Change:
    """What one statement did to the schema and what it costs on a live table."""
    algorithm: str = "NONE"
    rebuilds: bool = False
    tables: list[str] = field(default_factory=list)
    dropped: list[tuple[str, str]] = field(default_factory=list)
    renamed: list[tuple[str, str, str]] = field(default_factory=list)
    narrowed: list[tuple[str, str, list[str]]] = field(default_factory=list)

    def cost(self, algorithm: str, rebuilds: bool = False) -> None:
        if COST[algorithm] > COST[self.algorithm]:
            self.algorithm = algorithm
        self.rebuilds = self.rebuilds or rebuilds or algorithm == "COPY"

    @property
    def blocks_writes(self) -> bool:
        return self.algorithm == "COPY"


class Reader:
    def __init__(self, tokens: list[Token]):
        self.t, self.i = tokens, 0

    @property
    def done(self) -> bool:
        return self.i >= len(self.t)

    def peek(self, *words: str) -> bool:
        return not self.done and self.t[self.i].word(*words)

    def take(self, *words: str) -> bool:
        """Consumes the whole sequence of words, or nothing."""
        for k, w in enumerate(words):
            if self.i + k >= len(self.t) or not self.t[self.i + k].word(w):
                return False
        self.i += len(words)
        return True

    def op(self, text: str) -> bool:
        if not self.done and self.t[self.i].op(text):
            self.i += 1
            return True
        return False

    def next(self) -> Token:
        if self.done:
            raise NotRead("the statement ends too early")
        self.i += 1
        return self.t[self.i - 1]

    def name(self) -> str:
        token = self.next()
        if token.name is None:
            raise NotRead(f"expected a name, found {token.text}")
        return token.name

    def table(self) -> str:
        first = self.name()
        return self.name() if self.op(".") else first

    def group(self) -> list[Token]:
        if self.done or not self.t[self.i].op("("):
            raise NotRead("expected an opening bracket")
        end = closing(self.t, self.i)
        inside, self.i = self.t[self.i + 1:end], end + 1
        return inside


def text_of(tokens: list[Token]) -> str:
    out = ""
    for a, t in enumerate(tokens):
        tight = a == 0 or t.text in "().," or tokens[a - 1].text in "(."
        out += ("" if tight else " ") + (f"`{t.text}`" if t.kind == "quoted" else t.text)
    return out


def value_problem(col: Column, token: Token) -> tuple[int, str] | None:
    """Why a literal does not fit the column, as (error code, kind of message)."""
    if token.kind != "str":
        return None
    value = literal(token)
    if col.type == "enum" and value.rstrip(" ").lower() not in [a.lower() for a in col.args]:
        return 1265, f"Data truncated for column '{col.name}' at row 1"
    if col.type in ("varchar", "char") and len(value.rstrip(" ")) > int((col.args or ["1"])[0]):
        return 1406, f"Data too long for column '{col.name}' at row 1"
    return None


def check_default(col: Column) -> None:
    if col.default is None or col.default.upper() == "NULL" or col.default.startswith("("):
        return
    if col.type in NO_LITERAL_DEFAULT:
        raise SqlError(1101, f"BLOB, TEXT, GEOMETRY or JSON column '{col.name}' can't have a default value")
    token = statements(col.default)[0].tokens[0]
    bad = value_problem(col, token)
    numeric = col.type.endswith("int") or col.type in ("decimal", "float", "double")
    if bad or (numeric and token.kind == "str" and not literal(token).lstrip("-").replace(".", "", 1).isdigit()):
        raise SqlError(1067, f"Invalid default value for '{col.name}'")


def same_length_byte(old: int, new: int) -> bool:
    return (old * BYTES_PER_CHARACTER > 255) == (new * BYTES_PER_CHARACTER > 255)


class Schema:
    def __init__(self) -> None:
        self.tables: dict[str, Table] = {}
        self.stamp = object()  # a new one after every change, so results can be remembered per schema

    @classmethod
    def read(cls, text: str) -> "Schema":
        schema = cls()
        for s in statements(text):
            schema.apply(s)
        return schema

    def copy(self) -> "Schema":
        """Cheap, because a table is replaced and never changed in place (see _own)."""
        twin = Schema()
        twin.tables, twin.stamp = dict(self.tables), self.stamp
        return twin

    def _own(self, name: str) -> Table:
        self.tables[name] = copy.deepcopy(self.table(name))
        return self.tables[name]

    def table(self, name: str) -> Table:
        if name not in self.tables:
            raise SqlError(1146, f"Table '{name}' doesn't exist")
        return self.tables[name]

    def apply(self, s: Statement) -> Change:
        """All or nothing, like DDL on the server."""
        if s.unreadable:
            raise NotRead(s.unreadable)
        change = Change()
        r = Reader(s.tokens)
        if r.peek(*IGNORED) or r.peek(*DML):
            return change
        trial = self.copy()
        if r.take("CREATE", "TABLE"):
            trial._create(r, change)
        elif r.take("ALTER", "TABLE"):
            trial._alter(r, change)
        elif r.take("DROP", "TABLE"):
            trial._drop_tables(r, change)
        elif r.take("RENAME", "TABLE"):
            for part in split(r.t[r.i:]):
                p = Reader(part)
                old = p.table()
                if not p.take("TO"):
                    raise NotRead("RENAME TABLE without TO")
                trial._rename_table(old, p.table(), change)
        elif r.take("CREATE", "INDEX") or r.take("CREATE", "UNIQUE", "INDEX"):
            unique, name = r.t[1].word("UNIQUE"), r.name()
            if not r.take("ON"):
                raise NotRead("CREATE INDEX without ON")
            table = trial._own(r.table())
            trial._index(table, name, unique, r.group(), change)
        elif r.take("DROP", "INDEX"):
            name = r.name()
            if not r.take("ON"):
                raise NotRead("DROP INDEX without ON")
            trial._drop_index(trial._own(r.table()), name, change)
        else:
            raise NotRead(f"{' '.join(t.text for t in s.tokens[:2]).upper()} is not read by this tool")
        self.tables, self.stamp = trial.tables, object()
        return change

    # CREATE, DROP, RENAME

    def _create(self, r: Reader, change: Change) -> None:
        optional = r.take("IF", "NOT", "EXISTS")
        table = Table(r.table())
        if table.name in self.tables:
            if optional:
                return
            raise SqlError(1050, f"Table '{table.name}' already exists")
        if r.peek("LIKE", "AS", "SELECT"):
            raise NotRead("CREATE TABLE from another table is not read by this tool")
        scratch = Change()
        for part in split(r.group()):
            p = Reader(part)
            if p.peek("CHECK") or (p.peek("CONSTRAINT") and any(t.word("CHECK") for t in part[1:3])):
                continue  # the release that ran before this migration already lives with it
            if not self._key(table, p, scratch):
                self._add_column(table, p, scratch)
        self.tables[table.name] = table
        change.tables.append(table.name)
        change.cost("INSTANT")

    def _drop_tables(self, r: Reader, change: Change) -> None:
        optional = r.take("IF", "EXISTS")
        for part in split(r.t[r.i:]):
            name = Reader(part).table()
            if name not in self.tables and optional:
                continue
            if name not in self.tables:
                raise SqlError(1051, f"Unknown table '{name}'")
            change.dropped += [(name, c.name) for c in self.tables[name].columns]
            change.tables.append(name)
            del self.tables[name]
        change.cost("INSTANT")

    def _rename_table(self, old: str, new: str, change: Change) -> None:
        table = self._own(old)
        if new in self.tables:
            raise SqlError(1050, f"Table '{new}' already exists")
        del self.tables[old]
        table.name = new
        self.tables[new] = table
        change.tables.append(new)
        change.cost("INSTANT")

    # ALTER TABLE

    def _alter(self, r: Reader, change: Change) -> None:
        table = self._own(r.table())
        change.tables.append(table.name)
        for part in split(r.t[r.i:]):
            p = Reader(part)
            if p.peek("ALGORITHM", "LOCK"):
                continue
            if p.peek("ENGINE", "COMMENT", "AUTO_INCREMENT", "ROW_FORMAT"):
                raise NotRead("table options in ALTER TABLE are not read by this tool")
            self._spec(table, p, change)
            if not p.done:
                raise NotRead(f"cannot read '{text_of(p.t[p.i:])}'")
        self._asked_algorithm(r.t, change)

    def _asked_algorithm(self, tokens: list[Token], change: Change) -> None:
        for a, t in enumerate(tokens):
            if t.word("ALGORITHM"):
                asked = tokens[a + 1 + tokens[a + 1].op("=")].text.upper()
                if asked in COST and COST[asked] < COST[change.algorithm]:
                    raise SqlError(1846, f"ALGORITHM={asked} is not supported. MySQL needs {change.algorithm} here")
                if asked == "COPY":
                    change.cost("COPY")

    def _spec(self, table: Table, p: Reader, change: Change) -> None:
        if p.take("ADD"):
            if self._key(table, p, change):
                return
            p.take("COLUMN")
            if not p.done and p.t[p.i].op("("):
                for part in split(p.group()):
                    self._add_column(table, Reader(part), change)
            else:
                self._add_column(table, p, change)
        elif p.take("DROP"):
            self._drop(table, p, change)
        elif p.take("MODIFY"):
            p.take("COLUMN")
            name = p.name()
            self._redefine(table, name, name, p, change)
        elif p.take("CHANGE"):
            p.take("COLUMN")
            old = p.name()
            self._redefine(table, old, p.name(), p, change)
        elif p.take("RENAME", "COLUMN"):
            old = p.name()
            if not p.take("TO"):
                raise NotRead("RENAME COLUMN without TO")
            self._rename_column(table, self._column(table, old), p.name(), change)
        elif p.take("RENAME", "INDEX") or p.take("RENAME", "KEY"):
            old = p.name()
            p.take("TO")
            if old not in table.indexes:
                raise SqlError(1176, f"Key '{old}' doesn't exist in table '{table.name}'")
            table.indexes[p.name()] = table.indexes.pop(old)
            change.cost("INPLACE")
        elif p.take("RENAME"):
            p.take("TO") or p.take("AS")
            self._rename_table(table.name, p.table(), change)
        elif p.take("ALTER"):
            p.take("COLUMN")
            col = self._column(table, p.name())
            if p.take("SET", "DEFAULT"):
                col.default = self._default(p)
                check_default(col)
            elif p.take("DROP", "DEFAULT"):
                col.default = None
            else:
                raise NotRead("only SET DEFAULT and DROP DEFAULT are read after ALTER COLUMN")
            change.cost("INSTANT")
        else:
            raise NotRead(f"ALTER TABLE ... {p.t[p.i].text.upper() if not p.done else ''} is not read by this tool")

    def _column(self, table: Table, name: str) -> Column:
        col = table.get(name)
        if not col:
            raise SqlError(1054, f"Unknown column '{name}' in '{table.name}'")
        return col

    def _drop(self, table: Table, p: Reader, change: Change) -> None:
        if p.take("INDEX") or p.take("KEY"):
            self._drop_index(table, p.name(), change)
        elif p.take("FOREIGN", "KEY") or p.take("CONSTRAINT"):
            name = p.name()
            if name not in table.foreign:
                raise SqlError(1091, f"Can't DROP '{name}'; check that column/key exists")
            del table.foreign[name]
            change.cost("INPLACE")
        elif p.take("PRIMARY", "KEY"):
            table.indexes.pop("PRIMARY", None)
            change.cost("COPY")
        else:
            p.take("COLUMN")
            name = p.name()
            col = table.get(name)
            if not col:
                raise SqlError(1091, f"Can't DROP '{name}'; check that column/key exists")
            self._no_dependants(table, col)
            keyed = table.keyed(name)
            table.columns.remove(col)
            for key, (unique, cols) in list(table.indexes.items()):
                left = [c for c in cols if c.lower() != name.lower()]
                if left:
                    table.indexes[key] = (unique, left)
                else:
                    del table.indexes[key]
            if not col.generated:
                change.dropped.append((table.name, col.name))
            change.cost("INPLACE" if keyed else "INSTANT", keyed)

    def _drop_index(self, table: Table, name: str, change: Change) -> None:
        if name not in table.indexes:
            raise SqlError(1091, f"Can't DROP '{name}'; check that column/key exists")
        del table.indexes[name]
        change.tables.append(table.name)
        change.cost("INPLACE")

    def _no_dependants(self, table: Table, col: Column) -> None:
        for other in table.columns:
            if other.generated and col.name.lower() in [
                    t.text.lower() for t in statements(other.generated)[0].tokens if t.name]:
                raise SqlError(3108, f"Column '{col.name}' has a generated column dependency.")

    def _rename_column(self, table: Table, col: Column, new: str, change: Change) -> None:
        if new.lower() != col.name.lower():
            if table.get(new):
                raise SqlError(1060, f"Duplicate column name '{new}'")
            self._no_dependants(table, col)
        old = col.name
        change.renamed.append((table.name, old, new))
        col.name = new
        for key, (unique, cols) in table.indexes.items():
            table.indexes[key] = (unique, [new if c.lower() == old.lower() else c for c in cols])
        for key, (cols, ref) in table.foreign.items():
            table.foreign[key] = ([new if c.lower() == old.lower() else c for c in cols], ref)
        change.cost("INSTANT")

    def _redefine(self, table: Table, old_name: str, new_name: str, p: Reader, change: Change) -> None:
        old = self._column(table, old_name)
        before = table.columns.index(old)
        new = self._define(table, new_name, p, change)
        if new_name.lower() != old_name.lower():
            self._rename_column(table, old, new_name, change)
        table.columns[before] = new
        moved = self._place(table, new, p)
        change.cost("INSTANT")
        if new.shape != old.shape:
            self._retype(table, old, new, change)
        if new.nullable != old.nullable or moved:
            change.cost("INPLACE", True)

    def _retype(self, table: Table, old: Column, new: Column, change: Change) -> None:
        if old.type == new.type == "enum":
            lost = [a for a in old.args if a.lower() not in [b.lower() for b in new.args]]
            if lost:
                change.narrowed.append((table.name, new.name, lost))
            change.cost("INSTANT" if new.args[:len(old.args)] == old.args else "COPY")
        elif old.type == new.type == "varchar" and int(new.args[0]) >= int(old.args[0]) and same_length_byte(
                int(old.args[0]), int(new.args[0])):
            change.cost("INPLACE")
        else:
            change.cost("COPY")

    def _place(self, table: Table, col: Column, p: Reader) -> bool:
        before = table.columns.index(col)
        if p.take("FIRST"):
            table.columns.remove(col)
            table.columns.insert(0, col)
        elif p.take("AFTER"):
            anchor = self._column(table, p.name())
            table.columns.remove(col)
            table.columns.insert(table.columns.index(anchor) + 1, col)
        return table.columns.index(col) != before

    def _add_column(self, table: Table, p: Reader, change: Change) -> None:
        name = p.name()
        if table.get(name):
            raise SqlError(1060, f"Duplicate column name '{name}'")
        col = self._define(table, name, p, change)
        table.columns.append(col)
        self._place(table, col, p)
        change.cost("COPY" if col.auto or (col.generated and not col.virtual) else "INSTANT")

    def _default(self, p: Reader) -> str:
        if not p.done and p.t[p.i].op("("):
            return f"({text_of(p.group())})"
        sign = "-" if p.op("-") else ""
        token = p.next()
        text = sign + token.text
        if not p.done and p.t[p.i].op("("):
            text += f"({text_of(p.group())})"
        return text

    def _define(self, table: Table, name: str, p: Reader, change: Change) -> Column:
        kind = p.name().lower()
        if kind == "double":
            p.take("PRECISION")
        col = Column(name, ALIASES.get(kind, kind))
        if not p.done and p.t[p.i].op("("):
            col.args = [literal(t) if t.kind == "str" else t.text for t in p.group() if not t.op(",")]
        if col.type.endswith("int"):
            col.args = []  # a display width changes nothing
        if col.type == "varchar" and not (col.args and col.args[0].isdigit()):
            raise NotRead(f"VARCHAR column {name} has no length")
        while not p.done and not p.peek("FIRST", "AFTER"):
            if p.take("UNSIGNED"):
                col.unsigned = True
            elif p.take("NOT", "NULL"):
                col.nullable = False
            elif p.take("NULL") or p.take("SIGNED") or p.take("ZEROFILL") or p.take("VIRTUAL"):
                pass
            elif p.take("STORED"):
                col.virtual = False
            elif p.take("DEFAULT"):
                col.default = self._default(p)
            elif p.take("ON", "UPDATE"):
                self._default(p)
            elif p.take("AUTO_INCREMENT"):
                col.auto = True
            elif p.take("GENERATED", "ALWAYS", "AS") or p.take("AS"):
                inside = p.group()
                col.generated = text_of(inside)
                for a, t in enumerate(inside):
                    call = a + 1 < len(inside) and inside[a + 1].op("(")
                    if t.name and not call and not table.get(t.name) and not t.word("NULL", "AS", "CHAR", "SIGNED"):
                        raise SqlError(1054, f"Unknown column '{t.name}' in 'generated column function'")
            elif p.take("PRIMARY", "KEY") or p.take("PRIMARY"):
                table.indexes["PRIMARY"] = (True, [name])
                col.nullable = False
            elif p.take("UNIQUE", "KEY") or p.take("UNIQUE"):
                table.indexes[name] = (True, [name])
                change.cost("INPLACE", True)
            elif p.take("COMMENT") or p.take("COLLATE") or p.take("CHARACTER", "SET") or p.take("CHARSET"):
                p.next()
            elif p.take("REFERENCES"):
                p.table()  # MySQL parses an inline REFERENCES and ignores it
                p.group()
            else:
                raise NotRead(f"cannot read '{p.t[p.i].text}' in the definition of column {name}")
        check_default(col)
        return col

    # Keys

    def _key(self, table: Table, p: Reader, change: Change) -> bool:
        start, name = p.i, ""
        if p.take("CONSTRAINT") and not p.peek("PRIMARY", "UNIQUE", "FOREIGN", "CHECK"):
            name = p.name()
        if p.take("PRIMARY", "KEY"):
            cols = self._key_columns(table, p.group())
            table.indexes["PRIMARY"] = (True, cols)
            for c in cols:
                self._column(table, c).nullable = False
            change.cost("INPLACE", True)
        elif p.take("FOREIGN", "KEY"):
            if not p.t[p.i].op("("):
                name = name or p.name()
            cols = self._key_columns(table, p.group())
            if not p.take("REFERENCES"):
                raise NotRead("FOREIGN KEY without REFERENCES")
            ref = p.table()
            p.group()
            p.i = len(p.t)
            table.foreign[name or f"{table.name}_ibfk_{len(table.foreign) + 1}"] = (cols, ref)
            change.cost("COPY")
        elif p.peek("UNIQUE", "INDEX", "KEY", "FULLTEXT", "SPATIAL"):
            unique = p.take("UNIQUE")
            p.take("FULLTEXT") or p.take("SPATIAL")
            p.take("INDEX") or p.take("KEY")
            if not p.done and not p.t[p.i].op("("):
                name = p.name()
            inside = p.group()
            self._index(table, name, unique, inside, change)
            p.i = len(p.t)
        elif p.peek("CHECK"):
            raise NotRead("CHECK constraints are not read by this tool")
        else:
            p.i = start
            return False
        return True

    def _key_columns(self, table: Table, inside: list[Token]) -> list[str]:
        cols = []
        for part in split(inside):
            if not part or part[0].name is None:
                raise NotRead("an index on an expression is not read by this tool")
            if not table.get(part[0].name):
                raise SqlError(1072, f"Key column '{part[0].name}' doesn't exist in table")
            cols.append(part[0].name)
        return cols

    def _index(self, table: Table, name: str, unique: bool, inside: list[Token], change: Change) -> None:
        cols = self._key_columns(table, inside)
        name = name or cols[0]
        if name in table.indexes:
            raise SqlError(1061, f"Duplicate key name '{name}'")
        table.indexes[name] = (unique, cols)
        change.tables.append(table.name)
        change.cost("INPLACE", True)
