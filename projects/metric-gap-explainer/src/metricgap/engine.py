"""DuckDB behind a fence: the sample tables, a parser, and a clock on every query."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic

import duckdb

from . import sample, sqlmodel
from .sqlmodel import Node, Query, Unsupported

TABLES = {
    "plans": {"plan_id": "VARCHAR", "plan_name": "VARCHAR", "guaranteed_pct": "DOUBLE"},
    "coverage": {"member_id": "INTEGER", "plan_id": "VARCHAR", "tier": "VARCHAR", "start_date": "DATE", "end_date": "DATE"},
    "allowances": {"member_id": "INTEGER", "benefit_month": "DATE", "wallet": "VARCHAR", "funded": "DOUBLE"},
    "card_purchases": {"purchase_id": "INTEGER", "member_id": "INTEGER", "wallet": "VARCHAR", "purchased_on": "DATE",
                       "posted_on": "DATE", "amount": "DOUBLE", "status": "VARCHAR"},
}
SECONDS = 4.0
_deadline: ContextVar[tuple[float, float] | None] = ContextVar("deadline", default=None)


@contextmanager
def within(seconds: float):
    """One clock for all queries run inside, on top of the limit each query has."""
    mine = (monotonic() + seconds, seconds)
    outer = _deadline.get()
    token = _deadline.set(min(outer, mine) if outer else mine)
    try:
        yield
    finally:
        _deadline.reset(token)


def in_time() -> float:
    """Seconds left on that clock."""
    until, seconds = _deadline.get() or (float("inf"), 0)
    left = until - monotonic()
    if left <= 0:
        raise Unsupported(f"Comparing the two takes longer than {seconds:g} seconds, so it was stopped.")
    return left


@dataclass(frozen=True)
class Measure:
    total: float
    plans: dict[str, float]


@dataclass(frozen=True)
class Repeat:
    """A join that repeats rows whose columns are summed afterwards."""

    node: str
    relation: str
    rows: int
    repeated: list[str]


class Engine:
    def __init__(self, empty: bool = False):
        self.schema = TABLES
        self.db = duckdb.connect(config={"threads": "2", "memory_limit": "96MB"})
        self.db.execute("CREATE SCHEMA silver")
        for table, columns in TABLES.items():
            self.db.execute(f"CREATE TABLE silver.{table} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
        self.cache: OrderedDict[str, Measure] = OrderedDict()
        self.repeated: dict[str, list[Repeat]] = {}
        self.lock = threading.Lock()
        if not empty:
            for table, rows in sample.build().items():
                self.fill(table, rows)
        self.db.execute("SET temp_directory = ''")
        # From here on a query can reach neither files nor the network, and cannot change that.
        self.db.execute("SET enable_external_access = false")
        self.db.execute("SET lock_configuration = true")

    def fill(self, table: str, rows: list[tuple]) -> None:
        columns = TABLES[table]
        arrays = [list(c) for c in zip(*rows, strict=True)]
        casts = ", ".join(f"unnest(?::VARCHAR[])::{t}" for t in columns.values())
        self.db.execute(f"INSERT INTO silver.{table} SELECT {casts}", [[str(v) for v in a] for a in arrays])

    # ---- parser

    def parse_tree(self, sql: str) -> dict:
        return json.loads(self.db.cursor().execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])

    def render(self, expression: dict) -> str:
        shell = json.loads(self.db.cursor().execute("SELECT json_serialize_sql('SELECT 1')").fetchone()[0])
        shell["statements"][0]["node"]["select_list"] = [expression]
        text = self.db.cursor().execute("SELECT json_deserialize_sql(?::JSON)", [json.dumps(shell)]).fetchone()[0]
        return _unwrap(text.removeprefix("SELECT "))

    # ---- running

    def as_written(self, sql: str) -> dict[str, float]:
        """The number of each plan from the report's own text, past the parser."""
        return {str(plan): _number(value) for plan, value in self.rows(sql, bare_names=True)}

    def rows(self, sql: str, limit: float = SECONDS, bare_names: bool = False) -> list[tuple]:
        left = in_time()
        limit = min(limit, left)
        cursor = self.db.cursor()
        if bare_names:
            cursor.execute("USE silver")
        late = threading.Event()

        def stop():
            late.set()
            cursor.interrupt()

        clock = threading.Timer(limit, stop)
        clock.start()
        try:
            return cursor.execute(sql).fetchall()
        except duckdb.Error as e:
            if late.is_set():
                if limit == left:
                    in_time()
                raise Unsupported(f"The query was stopped after {limit:g} seconds.") from None
            raise Unsupported(f"The query does not run: {str(e).splitlines()[0][:200]}") from None
        finally:
            clock.cancel()

    def measure(self, q: Query, limit: float = SECONDS) -> Measure:
        sql = sqlmodel.render(q)
        key = _key(sql)
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
        plans = {}
        for plan, value in self.rows(sql, limit):
            plans[str(plan)] = _number(value)
        if not plans:
            raise Unsupported("The report returns no rows.")
        total = _number(self.rows(sqlmodel.render(q, total=True), limit)[0][0])
        found = Measure(total, dict(sorted(plans.items())))
        with self.lock:
            self.cache[key] = found
            if len(self.cache) > 2_000:
                self.cache.popitem(last=False)
        return found

    def repeats(self, q: Query) -> list[Repeat]:
        """Finds joins that match one row on the left more than once while a sum reads that left row."""
        key = _key(sqlmodel.render(q))
        with self.lock:
            if key in self.repeated:
                return self.repeated[key]
        found = []
        for name, node in q.nodes():
            summed = _summed(node)
            for i, join in enumerate(node.joins):
                left = [node.base, *(j.relation for j in node.joins[:i])]
                hurt = [r for r in left if r in summed]
                if not hurt:
                    continue
                before = self._count(q, node, node.joins[:i])
                # As a LEFT join it drops nothing, so every extra row is a repeated one.
                after = self._count(q, node, [*node.joins[:i], sqlmodel.Join(join.relation, "LEFT", join.on)])
                if after > before:
                    found.append(Repeat(name, join.relation, after - before, hurt))
        with self.lock:
            if len(self.repeated) > 500:
                self.repeated.clear()
            self.repeated[key] = found
        return found

    def _count(self, q: Query, node: Node, joins: list) -> int:
        probe = Query({n: c for n, c in q.ctes.items() if c is not node}, Node(node.base, joins, {}, {"n": "count(*)"}, ()), "n")
        return self.rows(sqlmodel.render(probe))[0][0]


def _key(sql: str) -> str:
    """Results are remembered by a hash, so no pasted query stays in memory."""
    return hashlib.sha256(sql.encode()).hexdigest()


def _number(value) -> float:
    if value is None or isinstance(value, (str, bytes)) or value != value or abs(value) == float("inf"):
        raise Unsupported("The report has a plan without a number, so the shares cannot be worked out.")
    return float(value)


def _summed(node: Node) -> set[str]:
    """Relations whose columns go into a sum, count or average. min, max and DISTINCT do not mind repeats."""
    text = " ".join(node.select.values())
    out = set()
    for call in re.finditer(r"\b(sum|count|avg|count_star)\((?!DISTINCT)([^()]*(?:\([^()]*\)[^()]*)*)\)", text):
        columns = set(re.findall(r"\b(\w+)\.\w+", call[2]))
        out |= columns or set(node.relations)
    return out


def _unwrap(text: str) -> str:
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        for i, c in enumerate(text):
            depth += (c == "(") - (c == ")")
            if depth == 0 and i < len(text) - 1:
                return text
        text = text[1:-1]
    return text
