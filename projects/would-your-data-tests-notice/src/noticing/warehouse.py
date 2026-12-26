"""Builds each version of a program's warehouse: the good loads, and one version per planted mistake."""
import re
import threading

import duckdb

from .checks import State, Test, failures, q
from .programs import LOADS, TODAY, Fault, Program

REF = re.compile(r"\{\{\s*(?:ref|source)\('(\w+)'\)\s*\}\}")


def connect(memory: str = "110MB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(config={"memory_limit": memory, "threads": 1, "autoinstall_known_extensions": False, "autoload_known_extensions": False})
    con.execute("set enable_external_access = false; set lock_configuration = true")
    return con


def fill(con, schema: str, table: str, columns: str, rows: list[tuple]) -> None:
    """One list per column, because row by row takes a hundred times as long."""
    con.execute(f"create table {q(schema)}.{q(table)} ({columns})")
    if rows:
        types = [c.strip().split(" ")[1] for c in columns.split(",")]
        picks = ", ".join(f"unnest(?::{t}[])" for t in types)
        con.execute(f"insert into {q(schema)}.{q(table)} select {picks}", [list(c) for c in zip(*rows, strict=True)])


def columns_of(con, schema: str) -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for table, column, kind in con.execute("select table_name, column_name, data_type from information_schema.columns where table_schema = ? "
                                           "order by table_name, ordinal_position", [schema]).fetchall():
        found.setdefault(table, {})[column] = kind
    return found


class Warehouse:
    def __init__(self, program: Program):
        self.program = program
        self.con = connect()
        self.lock = threading.Lock()
        self.sql = {m: program.text(m + ".sql") for m in program.models}
        self.good: list[State] = []
        before = None
        for i, day in enumerate(LOADS):
            name = f"load_{i + 1}"
            self.con.execute(f"create schema {name}")
            for table, (columns, rows) in program.rows(day).items():
                fill(self.con, name, table, columns, rows)
            self._models(name, self.sql)
            self.good.append(State(name, before, day))
            before = name
        self.now = self.good[-1]
        self.columns = columns_of(self.con, self.now.schema)
        self.sources = list(program.rows(TODAY))
        self.touched = {"mistake_" + f.id: {f.table, *program.models} for f in program.faults}
        self.bad = {f.id: self._plant(f) for f in program.faults}
        self._seen: dict[tuple[str, Test], int] = {}

    def _models(self, schema: str, sql: dict[str, str]) -> None:
        for name in self.program.models:
            body = REF.sub(lambda m: f"{q(schema)}.{q(m.group(1))}", sql[name])
            self.con.execute(f"create table {q(schema)}.{q(name)} as {body}")

    def _plant(self, f: Fault) -> State:
        s = "mistake_" + f.id
        now, before = self.now.schema, self.now.before
        self.con.execute(f"create schema {s}")
        for t in self.sources:
            kind = "table" if t == f.table else "view"
            self.con.execute(f"create {kind} {s}.{q(t)} as select * from {now}.{q(t)}")
        for statement in f.sql:
            self.con.execute(statement.format(t=f"{s}.{q(f.table)}", p=f"{before}.{q(f.table)}"))
        sql = dict(self.sql)
        if f.model:
            assert sql[f.model].count(f.old) == 1, f"{f.id}: the line to change must occur once"
            sql[f.model] = sql[f.model].replace(f.old, f.new)
        self._models(s, sql)
        return State(s, before, TODAY)

    def failures(self, t: Test, s: State) -> int:
        """Remembered, because a visitor's edit changes one test and leaves the others."""
        if s.schema in self.touched and not self.touched[s.schema] & {t.table, t.options.get("to")}:
            s = self.now
        with self.lock:
            key = (s.schema, t)
            if key not in self._seen:
                if len(self._seen) > 60_000:
                    self._seen.clear()
                self._seen[key] = failures(self.con, t, s)
            return self._seen[key]

    def report(self, s: State) -> dict[str, tuple[float, ...]]:
        picks = ", ".join(q(c) for c, _ in self.program.measures)
        with self.lock:
            rows = self.con.execute(f"select county_name, {picks} from {q(s.schema)}.{q(self.program.report)} order by 1").fetchall()
        return {str(name): tuple(float(v or 0) for v in values) for name, *values in rows}
