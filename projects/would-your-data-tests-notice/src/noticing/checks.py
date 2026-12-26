"""The kinds of data test this app runs. Each one becomes a query that counts what is wrong: 0 means the test is green."""
from dataclasses import dataclass, field
from datetime import date, timedelta

TOTAL = "matches_total"
CHANGE = "row_count_change"
LENGTH = "dbt_expectations.expect_column_value_lengths_to_equal"
COMBO = "dbt_utils.unique_combination_of_columns"
RANGE = "dbt_utils.accepted_range"
RECENCY = "dbt_utils.recency"
PROPORTION = "dbt_utils.not_null_proportion"

# kind -> (needs a column, needed arguments, optional arguments, minutes to add and review)
KINDS: dict[str, tuple[bool, tuple[str, ...], tuple[str, ...], int]] = {
    "not_null": (True, (), (), 10),
    "unique": (True, (), (), 10),
    "accepted_values": (True, ("values",), (), 15),
    "relationships": (True, ("to", "field"), (), 15),
    COMBO: (False, ("combination_of_columns",), (), 15),
    RANGE: (True, (), ("min_value", "max_value"), 15),
    PROPORTION: (True, ("at_least",), (), 15),
    RECENCY: (False, ("field", "datepart", "interval"), ("group_by_columns",), 20),
    LENGTH: (True, ("value",), (), 15),
    CHANGE: (False, ("max_percent",), ("group_by",), 45),
    TOTAL: (True, ("to", "field"), ("by", "max_percent"), 45),
}


class Wrong(ValueError):
    """Something in the visitor's input, said in a sentence they can act on."""


@dataclass(frozen=True)
class Test:
    __test__ = False
    kind: str
    table: str
    column: str | None = None
    args: tuple = ()
    warn: bool = False

    @property
    def options(self) -> dict:
        return dict(self.args)

    @property
    def minutes(self) -> int:
        return KINDS[self.kind][3]

    @property
    def label(self) -> str:
        where = f"{self.table}.{self.column}" if self.column else self.table
        o = self.options
        more = {
            "accepted_values": lambda: f": {len(o['values'])} values",
            "relationships": lambda: f" to {o['to']}.{o['field']}",
            COMBO: lambda: ": " + ", ".join(o["combination_of_columns"]),
            RANGE: lambda: ": " + (f"{o.get('min_value', 'any')} to {o.get('max_value', 'any')}"),
            PROPORTION: lambda: f": at least {o['at_least']}",
            RECENCY: lambda: f": {o['field']} within {o['interval']} days" + _per(o.get("group_by_columns")),
            LENGTH: lambda: f": {o['value']}",
            CHANGE: lambda: f": at most {o['max_percent']}%" + _per(o.get("group_by")),
            TOTAL: lambda: f" against {o['to']}.{o['field']}" + _per(o.get("by")),
        }.get(self.kind, lambda: "")()
        return f"{self.kind.split('.')[-1]} on {where}{more}"


def _per(columns) -> str:
    return f", per {', '.join(columns)}" if columns else ""


@dataclass
class State:
    """One version of the warehouse: a schema, the load before it, and the day it was loaded."""
    schema: str
    before: str | None
    today: date
    columns: dict[str, dict[str, str]] = field(default_factory=dict)


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def check_names(t: Test, columns: dict[str, dict[str, str]]) -> None:
    """Names go into the query as identifiers, so each must be a table or column that exists."""
    def need(table: str, column: str | None) -> None:
        if table not in columns:
            raise Wrong(f"There is no table {table}.")
        if column is not None and column not in columns[table]:
            raise Wrong(f"The table {table} has no column {column}.")

    need(t.table, t.column)
    o = t.options
    if t.kind in ("relationships", TOTAL):
        need(o["to"], o["field"])
    for key in ("combination_of_columns", "group_by_columns", "group_by", "by"):
        for c in o.get(key, ()):
            need(t.table, c)
            if key == "by":
                need(o["to"], c)
    if t.kind == RECENCY:
        need(t.table, o["field"])
        if columns[t.table][o["field"]] != "DATE":
            raise Wrong(f"recency needs a date column, and {t.table}.{o['field']} is not one.")
    if t.kind in (RANGE, TOTAL):
        for table, column in [(t.table, t.column)] + ([(o["to"], o["field"])] if t.kind == TOTAL else []):
            if not columns[table][column].startswith(("INT", "BIGINT", "DOUBLE", "DECIMAL", "HUGEINT")):
                raise Wrong(f"{t.kind} needs a number, and {table}.{column} is not one.")


def failures(con, t: Test, s: State) -> int:
    """How many rows or groups break the test in this version of the warehouse."""
    o = t.options
    here = f"{q(s.schema)}.{q(t.table)}"
    c = q(t.column) if t.column else ""

    def one(sql: str, *params) -> int:
        return int(con.execute(sql, list(params)).fetchone()[0] or 0)

    if t.kind == "not_null":
        return one(f"select count(*) from {here} where {c} is null")
    if t.kind == "unique":
        return one(f"select count(*) from (select 1 from {here} where {c} is not null group by {c} having count(*) > 1)")
    if t.kind == "accepted_values":
        values = [str(v) for v in o["values"]]
        return one(f"select count(*) from {here} where {c} is not null and not list_contains(?::varchar[], {c}::varchar)", values)
    if t.kind == "relationships":
        to = f"{q(s.schema)}.{q(o['to'])}"
        return one(f"select count(*) from {here} as x where x.{c} is not null and not exists "
                   f"(select 1 from {to} as y where y.{q(o['field'])}::varchar = x.{c}::varchar)")
    if t.kind == COMBO:
        cols = ", ".join(q(x) for x in o["combination_of_columns"])
        return one(f"select count(*) from (select 1 from {here} group by {cols} having count(*) > 1)")
    if t.kind == RANGE:
        parts, params = [], []
        for key, op in (("min_value", "<"), ("max_value", ">")):
            if o.get(key) is not None:
                parts.append(f"{c} {op} ?")
                params.append(o[key])
        return one(f"select count(*) from {here} where {' or '.join(parts)}", *params)
    if t.kind == PROPORTION:
        return one(f"select case when count({c}) < ? * count(*) then 1 else 0 end from {here}", o["at_least"])
    if t.kind == LENGTH:
        return one(f"select count(*) from {here} where {c} is not null and length({c}::varchar) <> ?", o["value"])
    if t.kind == RECENCY:
        oldest = s.today - timedelta(days=o["interval"])
        groups = ", ".join(q(x) for x in o.get("group_by_columns", ()))
        tail = f" group by {groups}" if groups else ""
        return one(f"select count(*) from (select max({q(o['field'])}) as newest from {here}{tail}) where newest is null or newest < ?", oldest)
    if t.kind == CHANGE:
        if s.before is None:
            return 0
        then = f"{q(s.before)}.{q(t.table)}"
        g = [q(x) for x in o.get("group_by", ())]
        pick = ", ".join(g) + ", " if g else ""
        tail = f" group by {', '.join(g)}" if g else ""
        on = " and ".join(f"a.{x} is not distinct from b.{x}" for x in g) or "true"
        return one(f"select count(*) from (select {pick}count(*) as n from {here}{tail}) as a full join "
                   f"(select {pick}count(*) as n from {then}{tail}) as b on {on} "
                   "where coalesce(b.n, 0) = 0 and coalesce(a.n, 0) > 0 or abs(coalesce(a.n, 0) - b.n) * 100.0 > ? * b.n", o["max_percent"])
    if t.kind == TOTAL:
        to = f"{q(s.schema)}.{q(o['to'])}"
        g = [q(x) for x in o.get("by", ())]
        pick = ", ".join(g) + ", " if g else ""
        tail = f" group by {', '.join(g)}" if g else ""
        on = " and ".join(f"a.{x} is not distinct from b.{x}" for x in g) or "true"
        return one(f"select count(*) from (select {pick}coalesce(sum({c}), 0) as n from {here}{tail}) as a full join "
                   f"(select {pick}coalesce(sum({q(o['field'])}), 0) as n from {to}{tail}) as b on {on} "
                   "where abs(coalesce(a.n, 0) - coalesce(b.n, 0)) * 100.0 > ? * abs(coalesce(b.n, 0)) + 0.000001", o.get("max_percent", 0))
    raise Wrong(f"The test {t.kind} is not known here.")
