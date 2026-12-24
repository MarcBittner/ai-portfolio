"""Run one feature query twice: on everything the warehouse holds today, and on what it held before each order."""

import json
import threading
import time

import duckdb
import numpy as np

ORDER_COLUMNS = ("order_id", "ordered_at", "buyer_id", "device_id", "ship_address_id", "amount", "account_age_days",
                 "ip_ship_km", "express", "avs_match")
CHARGEBACK_COLUMNS = ("order_id", "buyer_id", "device_id", "ship_address_id", "amount", "disputed_at", "loaded_at")
TABLES = ("orders", "order_history", "chargebacks")
FUNCTIONS = set("""
count count_star sum avg min max median stddev stddev_samp var_samp bool_or bool_and count_if quantile_cont
row_number rank dense_rank lag lead first_value last_value
abs ceil floor round ln log log2 log10 sqrt exp pow power sign greatest least coalesce ifnull nullif if
date_diff datediff date_sub date_part date_trunc epoch hour day week month year dayofweek isodow to_days to_hours
to_minutes to_seconds to_weeks to_months length lower upper concat contains starts_with
""".split())
CLOCK = {"current_date", "current_time", "current_timestamp", "localtime", "localtimestamp"}
CLOCK_HELP = "A replay cannot turn back the clock. Use o.cutoff_at."
NUMERIC = ("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT",
           "UHUGEINT", "FLOAT", "DOUBLE", "DECIMAL", "BOOLEAN")


class FeatureError(ValueError):
    """The query cannot be used as a feature. The message is written for the person who typed it."""


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def check_sql(con, sql: str) -> None:
    if not sql.strip():
        raise FeatureError("The query is empty.")
    if len(sql) > 6000:
        raise FeatureError("The query is longer than 6,000 characters.")
    try:
        tree = json.loads(con.execute("SELECT json_serialize_sql(?::VARCHAR)", [sql]).fetchone()[0])
    except RecursionError:
        raise FeatureError("The query is nested too deeply.") from None
    if tree["error"]:
        if tree["error_type"] == "parser":
            text = _plain(tree["error_message"])
            raise FeatureError(text[:1].upper() + text[1:])
        raise FeatureError("Write one SELECT that returns order_id and value.")
    if len(tree["statements"]) != 1:
        raise FeatureError("Write one SELECT, not several statements.")

    nodes = list(_walk(tree))
    named = {entry["key"].lower() for x in nodes if isinstance(x.get("cte_map"), dict) for entry in x["cte_map"]["map"]}
    clash = {x for x in named if x in TABLES or x.startswith("base_") or x == "feature"}
    if clash:
        raise FeatureError(f"Give the WITH part another name than {clash.pop()}.")
    for x in nodes:
        kind = x.get("type")
        if kind == "TABLE_FUNCTION":
            name = x["function"].get("function_name", "this table function")
            raise FeatureError(f"{name} is not available here. Read from {', '.join(TABLES)}.")
        if kind in ("PIVOT", "SHOW_REF"):
            raise FeatureError("PIVOT and SHOW are not available here.")
        if x.get("sample"):
            raise FeatureError("A random sample gives another value each time, so it cannot be replayed.")
        if kind == "BASE_TABLE":
            path = x["qualified_name"]["path"]
            if len(path) != 1 or path[0].lower() not in named | set(TABLES):
                raise FeatureError(f"There is no table {'.'.join(path)}. Read from {', '.join(TABLES)}.")
        if x.get("class") in ("FUNCTION", "WINDOW") and not x.get("is_operator"):
            name = x["function_name"].lower()
            if name in ("now", "today", "get_current_timestamp"):
                raise FeatureError(f"{name}() is the time of the run, not of the order. {CLOCK_HELP}")
            if name not in FUNCTIONS:
                raise FeatureError(f"The function {name} is not available here.")
        if x.get("class") == "COLUMN_REF" and x["column_names"][-1].lower() in CLOCK:
            raise FeatureError(f"{x['column_names'][-1]} is the time of the run, not of the order. {CLOCK_HELP}")


def split_same_day(day, *keys):
    """Number the orders of a day so that no two in one batch share a buyer, a device or an address.

    The rest of the day is split in two at random. A query that compares orders of one day in another way, by amount
    for example, then sees fewer of them than the backfill did.
    """
    half = np.random.default_rng(0).integers(0, 2, len(day))
    out = np.zeros(len(day), dtype=np.int64)
    current, seen = None, []
    for i, d in enumerate(day):
        if d != current:
            current, seen = d, [set(), set()]
        mine = {(k, v[i]) for k, v in enumerate(keys)}
        first = int(half[i])
        turns = [first, 1 - first, *range(2, len(seen))]
        b = next((b for b in turns if not seen[b] & mine), len(seen))
        if b == len(seen):
            seen.append(set())
        seen[b] |= mine
        out[i] = b
    return out


class Warehouse:
    seconds = 15.0

    def __init__(self, orders: dict, chargebacks: dict):
        orders = {k: np.asarray(orders[k]) for k in ORDER_COLUMNS}
        chargebacks = {k: np.asarray(chargebacks[k]) for k in CHARGEBACK_COLUMNS}
        self.orders, self.chargebacks = orders, chargebacks
        self.ids = orders["order_id"]
        self.day = orders["ordered_at"].astype("datetime64[D]")
        if len(self.ids) > 1 and not ((np.diff(self.ids) > 0).all() and (np.diff(self.day.astype(int)) >= 0).all()):
            raise ValueError("orders must be sorted by order_id and by day")
        self.batch = split_same_day(self.day, orders["buyer_id"], orders["device_id"], orders["ship_address_id"])
        self.con = duckdb.connect(":memory:")
        self._load("base_orders", orders | {"batch": self.batch})
        self._load("base_chargebacks", chargebacks)
        self.con.execute("""
            SET threads = 1; SET memory_limit = '64MB'; SET temp_directory = ''; SET enable_external_access = false;
            SET python_enable_replacements = false; SET lock_configuration = true""")

    @classmethod
    def from_rows(cls, orders: list[dict], chargebacks: list[dict]):
        def column(rows, name):
            values = [r[name] for r in rows]
            return np.array(values, dtype="datetime64[us]" if name.endswith("_at") else None if rows else "int64")
        return cls({k: column(orders, k) for k in ORDER_COLUMNS},
                   {k: column(chargebacks, k) for k in CHARGEBACK_COLUMNS})

    def _load(self, name, columns):
        self.con.register("incoming", columns)
        self.con.execute(f"CREATE TABLE {name} AS SELECT * FROM incoming")
        self.con.unregister("incoming")

    def _open(self, sql, scope, known):
        con = self.con.cursor()
        check_sql(con, sql)
        columns = ", ".join(ORDER_COLUMNS)
        con.execute(f"""
            CREATE TEMP VIEW orders AS
              SELECT {columns}, date_trunc('day', ordered_at)::TIMESTAMP AS cutoff_at FROM base_orders WHERE {scope};
            CREATE TEMP VIEW order_history AS SELECT * FROM
              (SELECT {columns}, ordered_at + INTERVAL 1 HOUR AS loaded_at FROM base_orders) WHERE {known};
            CREATE TEMP VIEW chargebacks AS SELECT * FROM base_chargebacks WHERE {known}""")
        try:
            con.execute(f"CREATE TEMP VIEW feature AS\n{sql}")
            types = {row[0]: str(row[1]) for row in con.execute("DESCRIBE feature").fetchall()}
        except duckdb.Error as e:
            raise FeatureError(_plain(e)) from None
        if "order_id" not in types or "value" not in types:
            raise FeatureError("The query must return two columns named order_id and value.")
        if not types["value"].startswith(NUMERIC) or types["value"].endswith("]"):
            raise FeatureError(f"value must be a number. It is {types['value']}.")
        if not types["order_id"].startswith(NUMERIC) or types["order_id"].endswith("]"):
            raise FeatureError("order_id must be the order_id from orders.")
        return con

    def _run(self, con, values, asked=None):
        """Fill in the values. In a replay only the orders asked for count: an earlier order is already decided."""
        ids = self.ids
        # One row too many proves that an order came back twice. Without the limit a cross join fills the memory.
        got = con.execute("SELECT order_id::BIGINT AS i, value::DOUBLE AS v FROM feature "
                          f"LIMIT {len(ids) + 1}").fetchnumpy()
        i = np.ma.filled(got["i"], -1)
        v = np.ma.filled(got["v"].astype(float), np.nan)
        at = np.searchsorted(ids, i)
        known = at < len(ids)
        known[known] = ids[at[known]] == i[known]
        if not known.all():
            raise FeatureError(f"The query returned order_id {i[~known][0]}, which is not in the orders it was given.")
        if len(np.unique(at)) != len(at):
            twice = ids[np.flatnonzero(np.bincount(at) > 1)[0]]
            raise FeatureError(f"Order {twice} came back in more than one row. A join multiplied it: add a GROUP BY.")
        if asked is not None:
            mine = asked[at]
            at, v = at[mine], v[mine]
        values[at] = np.where(np.isfinite(v), v, np.nan)

    def _guarded(self, con, work):
        """Interrupt again and again after the deadline: one signal can fall between two queries and be lost."""
        done = threading.Event()

        def watch():
            if done.wait(self.seconds):
                return
            while not done.wait(.05):
                con.interrupt()

        threading.Thread(target=watch, daemon=True).start()
        try:
            return work()
        except duckdb.InterruptException:
            raise FeatureError(f"The query was stopped after {self.seconds:g} seconds.") from None
        except duckdb.OutOfMemoryException:
            raise FeatureError("The query was stopped: it needs more memory than this machine gives it.") from None
        except duckdb.Error as e:
            raise FeatureError(_plain(e)) from None
        finally:
            done.set()
            con.close()

    def backfill(self, sql: str) -> np.ndarray:
        con = self._open(sql, "true", "true")
        values = np.full(len(self.ids), np.nan)
        self._guarded(con, lambda: self._run(con, values))
        return values

    def replay(self, sql: str, lo: int = 0, hi: int | None = None, progress=lambda done, of: None) -> np.ndarray:
        """Values for orders lo to hi. Every day is asked again with only the rows loaded before it began."""
        hi = len(self.ids) if hi is None else hi
        con = self._open(sql, "date_trunc('day', ordered_at) = getvariable('cutoff') AND batch = getvariable('batch')",
                         "loaded_at < getvariable('cutoff')")
        values = np.full(len(self.ids), np.nan)
        days = np.unique(self.day[lo:hi])
        deadline = time.monotonic() + self.seconds

        def work():
            for n, day in enumerate(days):
                today = (self.day == day)
                for b in range(self.batch[today].max() + 1):
                    if time.monotonic() > deadline:
                        raise duckdb.InterruptException()
                    con.execute(f"SET VARIABLE cutoff = TIMESTAMP '{day} 00:00:00'; SET VARIABLE batch = {b}")
                    self._run(con, values, today & (self.batch == b))
                progress(n + 1, len(days))

        self._guarded(con, work)
        return values[lo:hi]


def _plain(e: Exception | str) -> str:
    if "max_expression_depth" in str(e):
        return "The query is nested too deeply."
    text = str(e).split("\n\nLINE ")[0].split("\nLINE ")[0].strip()
    text = text.split("Error: ", 1)[-1].replace("\n", " ")
    return text[:300]


def differs(a, b):
    """Two values differ unless both are missing or they agree to nine digits."""
    same = np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True)
    return ~same
