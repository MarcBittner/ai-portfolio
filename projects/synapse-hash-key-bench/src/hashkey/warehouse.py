"""Counts, on the sample rows, everything the planner needs to know about a query."""
from __future__ import annotations

import re
import threading
from collections import OrderedDict

import duckdb
import numpy as np

from .model import DISTRIBUTIONS, REPLICATE_LIMIT_GB, Design, Query, ReaderError
from .planner import Stage, Stats
from .sample import SAMPLE_ROWS, TABLES, build
from .sql import read_query

MAX_JOINED = 3_000_000
SECONDS = 8
# DuckDB's hash stands in for the one of the pool: other rows meet, but equal values still go to the same place.
SPOT = f"CAST(hash({{}}) % {DISTRIBUTIONS} AS UTINYINT)"

KEYS = {
    "fact_order_line": ["order_id", "customer_key", "product_key", "order_date_key"],
    "fact_order": ["order_id", "customer_key", "order_date_key"],
    "fact_card_payment": ["order_id", "payment_id"],
    "dim_customer": ["customer_key"],
    "dim_product": ["product_key"],
    "dim_date": ["order_date_key"],
}


def _spot(column: str, declared: str, wanted: str) -> str:
    if "CHAR" in declared and wanted in ("INT", "BIGINT"):
        # What is no number keeps its own place, as it does in the rebuilt table's leftover column.
        return SPOT.format(f"coalesce(try_cast({column} AS BIGINT), 0)")
    return SPOT.format(column)


class Warehouse:
    """One sample at a time, and the counts of many; a lock keeps two readers from sharing a connection."""

    def __init__(self) -> None:
        self.con = self._connect()
        self.lock = threading.Lock()
        self.share: float | None = None
        self.cache: OrderedDict[tuple[float, str], Stats] = OrderedDict()
        self.spreads: dict[tuple[float, str, str], dict] = {}

    @staticmethod
    def _connect() -> duckdb.DuckDBPyConnection:
        con = duckdb.connect(config={"threads": 1, "memory_limit": "120MB", "max_temp_directory_size": "0KB"})
        con.execute("SET temp_directory = ''")  # too large a join is refused, not written to disk
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
        return con

    def _load(self, share: float) -> None:
        if self.share != share:
            self.share = None
            self.con.close()
            self.con = self._connect()
            build(self.con, share)
            self.share = share

    def spread(self, share: float, table: str, column: str) -> dict:
        """Rows of a table in each distribution when it is hashed on a column, and the value that weighs most in the fullest one."""
        key = (share, table, column)
        with self.lock:
            if key not in self.spreads:
                self._load(share)
                spot = SPOT.format(column)
                rows = np.zeros(DISTRIBUTIONS)
                for d, n in self.con.execute(f"SELECT {spot}, count(*) FROM {table} GROUP BY 1").fetchall():
                    rows[d] = n
                hot = int(rows.argmax())
                value, n = self.con.execute(
                    f"SELECT {column}, count(*) AS n FROM {table} WHERE {spot} = {hot} GROUP BY 1 ORDER BY n DESC, 1 LIMIT 1").fetchone()
                scale = TABLES[table].scale
                self.spreads[key] = {"rows": (rows * scale).tolist(), "hot": hot, "value": str(value), "value_rows": n * scale}
            return self.spreads[key]

    def not_numbers(self, share: float, table: str, column: str) -> int:
        with self.lock:
            self._load(share)
            n = self.con.execute(f"SELECT count(*) FROM {table} WHERE try_cast({column} AS BIGINT) IS NULL AND {column} IS NOT NULL")
            return n.fetchone()[0] * TABLES[table].scale

    def stats(self, share: float, name: str, runs: int, sql: str) -> Stats:
        key = (share, sql)
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            self._load(share)
            query = read_query(self.con, name, runs, sql)
            timer = threading.Timer(SECONDS, self.con.interrupt)
            timer.start()
            try:
                stats = self._count(query)
            except duckdb.InterruptException:
                raise ReaderError(f"{name}: counting the rows took longer than {SECONDS} seconds.") from None
            except duckdb.OutOfMemoryException:
                raise ReaderError(f"{name}: this join needs more memory than this page has. Filter more rows or group by fewer columns.") from None
            except duckdb.Error as e:
                raise ReaderError(f"{name}: {str(e).splitlines()[0]}") from None
            finally:
                timer.cancel()
                for (t,) in self.con.execute("SELECT table_name FROM duckdb_tables() WHERE temporary").fetchall():
                    self.con.execute(f"DROP TABLE temp.{t}")
            self.cache[key] = stats
            if len(self.cache) > 80:
                self.cache.popitem(last=False)
            return stats

    def _count(self, q: Query) -> Stats:
        n = len(q.tables)
        tables = [TABLES[t] for t in q.tables]

        # Columns that a join makes equal share a class; the class has the name of its first column.
        classes = {(i, c): f"{q.tables[i]}.{c}" for i, t in enumerate(tables) for c in {*KEYS[t.name], *q.used[i]}}
        for e in q.edges:
            old, new = classes[(e.right, e.right_column)], classes[(e.left, e.left_column)]
            classes = {k: new if v == old else v for k, v in classes.items()}
        types = {(i, c): tables[i].column(c).type for i, c in classes}
        wanted: dict[str, set[str]] = {}
        for k, c in classes.items():
            wanted.setdefault(c, set()).add(types[k])
        for (i, c), group in classes.items():
            if c in tables[i].numeric_text:
                wanted[group].add("BIGINT")

        keep = [{*KEYS[t.name]} | {c for i, c in [*q.groups, *q.distinct] if i == at} for at, t in enumerate(tables)]
        for e in q.edges:
            keep[e.left].add(e.left_column)
            keep[e.right].add(e.right_column)
        widths = [sum(t.column(c).width for c in q.used[i]) or min(c.width for c in t.columns) for i, t in enumerate(tables)]

        def measure(source: str, mask: int) -> Stage:
            members = [i for i in range(n) if mask >> i & 1]
            spots: dict[tuple[str, str], str] = {}
            for (i, c), group in sorted(classes.items(), key=lambda kv: (kv[0][0] in q.outer, kv[0])):
                if i in members and c in keep[i]:
                    for t in wanted[group]:
                        spots.setdefault((group, t), _spot(f"t{i}_{c}", types[(i, c)], t))
            found = self.con.execute(f"SELECT {', '.join(f'{s} AS s{k}' for k, s in enumerate(spots.values()))} FROM {source}").fetchnumpy()
            scale = max(tables[i].scale for i in members)
            hist = {key: np.bincount(np.ma.filled(found[f"s{k}"], 0), minlength=DISTRIBUTIONS) * float(scale) for k, key in enumerate(spots)}
            return Stage(len(found["s0"]) * float(scale), sum(widths[i] for i in members), hist)

        base, stages = [], {}
        later = {k for k, (mask, _) in enumerate(q.filters) if any(mask >> i & 1 for i in q.outer)}
        for i, t in enumerate(tables):
            # A column that is only selected counts in the width; the working tables do not need its values.
            columns = keep[i] | {c for c in q.used[i] if any(re.search(rf"\bt{i}_{c}\b", text) for _, text in q.filters)}
            everything = f"(SELECT {', '.join(f'{c} AS t{i}_{c}' for c in sorted(columns))} FROM {t.name})"
            base.append(measure(everything, 1 << i))
            own = [text for k, (mask, text) in enumerate(q.filters) if mask in (0, 1 << i) and k not in later]
            self.con.execute(f"CREATE TEMP TABLE w{1 << i} AS SELECT * FROM {everything} x WHERE {' AND '.join(f'({f})' for f in own) or 'true'}")
            stages[1 << i] = measure(f"w{1 << i}", 1 << i)

        grows: dict[int, list[tuple[int, int, list]]] = {}  # working table -> the joins made from it
        known = {1 << i for i in range(n)}
        for mask in sorted(range(1, 1 << n), key=lambda m: (m.bit_count(), m)):
            if mask.bit_count() < 2 or any(mask >> i & 1 and need & ~mask for i, need in q.outer.items()):
                continue
            for i in sorted(range(n), key=lambda i: (i not in q.outer, -i)):
                rest = mask & ~(1 << i)
                edges = [e for e in q.edges if {e.left, e.right} >= {i} and rest >> (e.right if e.left == i else e.left) & 1]
                if mask >> i & 1 and rest in known and edges:
                    known.add(mask)
                    grows.setdefault(rest, []).append((mask, i, edges))
                    break

        def grow(rest: int) -> None:
            """Depth first, so that only the joins on the way to the current one are in memory."""
            for mask, i, edges in grows.get(rest, []):
                self._join(q, stages, mask, rest, i, edges, later)
                stages[mask] = measure(f"w{mask}", mask)
                grow(mask)
                if mask != full:  # the groups are counted on the full join
                    self.con.execute(f"DROP TABLE w{mask}")

        full = (1 << n) - 1
        for i in range(n):
            grow(1 << i)
        if full not in stages:
            raise ReaderError(f"{q.name}: the joins do not connect all tables.")
        by_key = {t.key: t.scale for t in TABLES.values() if t.key}

        def count(columns: list[tuple[int, str]]) -> float:
            """Groups in the pool: the groups of the sample, times the scale when a growing key is among them."""
            if not columns:
                return 1.0
            names = ", ".join(f"t{i}_{c}" for i, c in columns)
            found = self.con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {names} FROM w{full})").fetchone()[0]
            return max(1.0, min(stages[full].rows, found * float(max(by_key.get(c, 1) for _, c in columns))))

        group_width = 16.0 + sum(tables[i].column(c).width for i, c in {*q.groups, *q.distinct})
        return Stats(q, classes, types, base, stages, {classes[g] for g in q.groups}, count([*q.groups, *q.distinct]), group_width,
                     {classes[d] for d in q.distinct}, count(q.groups))

    def _join(self, q: Query, stages: dict[int, Stage], mask: int, rest: int, i: int, edges, later: set[int]) -> None:
        on, left_keys, right_keys = [], [], []
        for e in edges:
            (a, ac), (b, bc) = ((e.left, e.left_column), (e.right, e.right_column)) if e.right == i else ((e.right, e.right_column), (e.left, e.left_column))
            a_text, b_text = (TABLES[q.tables[x]].column(c).is_text for x, c in ((a, ac), (b, bc)))
            left = f"try_cast(t{a}_{ac} AS BIGINT)" if a_text and not b_text else f"t{a}_{ac}"
            right = f"try_cast(t{b}_{bc} AS BIGINT)" if b_text and not a_text else f"t{b}_{bc}"
            left_keys.append(left)
            right_keys.append(right)
            on.append(f"{left} = {right}")
        # Two tables that both repeat a key can make billions of rows; count before making them.
        ask, many = ", ".join, "count(*) AS n FROM"
        pairs = self.con.execute(
            f"SELECT coalesce(sum(a.n * b.n), 0) FROM (SELECT {ask(f'{k} AS k{x}' for x, k in enumerate(left_keys))}, {many} w{rest} GROUP BY ALL) a"
            f" JOIN (SELECT {ask(f'{k} AS k{x}' for x, k in enumerate(right_keys))}, {many} w{1 << i} GROUP BY ALL) b"
            f" ON {' AND '.join(f'a.k{x} = b.k{x}' for x in range(len(on)))}").fetchone()[0]
        if pairs > MAX_JOINED:
            key = " and ".join(sorted({e.left_column for e in edges}))
            raise ReaderError(f"{q.name}: joining {q.tables[i]} on {key} pairs repeated keys and makes {pairs:,} rows from the sample. "
                              "Join on a key that is unique on one side.")
        ready = [text for k, (need, text) in enumerate(q.filters)
                 if need & ~mask == 0 and (need.bit_count() > 1 or k in later) and not (need & ~rest == 0 and need.bit_count() > 0)]
        self.con.execute(
            f"CREATE TEMP TABLE w{mask} AS SELECT * FROM w{rest} {'LEFT ' if i in q.outer else ''}JOIN w{1 << i} ON {' AND '.join(on)}"
            f" WHERE {' AND '.join(f'({f})' for f in ready) or 'true'}")


def candidates() -> dict[str, list[Design]]:
    out = {}
    for name, t in TABLES.items():
        options = [Design("HASH", k) for k in KEYS[name]] + [Design("HASH", k, True) for k in t.numeric_text] + [Design("ROUND_ROBIN")]
        if size_gb(name) <= REPLICATE_LIMIT_GB:
            options.append(Design("REPLICATE"))
        out[name] = options
    return out


def size_gb(name: str) -> float:
    t = TABLES[name]
    return row_count(name) * sum(c.width for c in t.columns) / 1e9


def row_count(name: str) -> int:
    return SAMPLE_ROWS[name] * TABLES[name].scale
