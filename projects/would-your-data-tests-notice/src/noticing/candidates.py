"""Tests that would fit the data: each is drawn from what the good loads have in common, and thrown out when it cries wolf on one of them."""
import math

from .checks import CHANGE, COMBO, KINDS, LENGTH, RANGE, RECENCY, TOTAL, State, Test, q

NUMBERS = ("INT", "BIGINT", "DOUBLE", "DECIMAL", "HUGEINT")


def is_number(kind: str) -> bool:
    return kind.startswith(NUMBERS)


def round_up(x: float) -> float:
    """The next number with one leading digit, so that a limit reads like a choice and not like a measurement."""
    if x <= 0:
        return 0
    step = 10 ** math.floor(math.log10(x))
    up = math.ceil(x / step - 1e-9) * step
    return int(up) if up >= 1 else round(up, 6)


def draw(con, columns: dict[str, dict[str, str]], goods: list[State], groups: tuple[str, ...]) -> list[Test]:
    found: list[Test] = []

    def ask(sql: str, table: str):
        return [con.execute(sql.replace("{t}", f"{q(s.schema)}.{q(table)}")).fetchone() for s in goods]

    def make(kind: str, table: str, column: str | None = None, **args) -> None:
        found.append(Test(kind, table, column, tuple(sorted(args.items()))))

    ids: list[tuple[str, str]] = []
    for table, cols in columns.items():
        for c, kind in cols.items():
            n = q(c)
            stats = ask(f"select count(*), count({n}), count(distinct {n}) from {{t}}", table)
            whole = all(a == b for a, b, _ in stats)
            single = all(b == d and a > 1 for a, b, d in stats)
            if whole:
                make("not_null", table, c)
            if single and kind in ("VARCHAR", "INTEGER", "BIGINT"):
                make("unique", table, c)
                ids.append((table, c))
            elif kind == "VARCHAR" and max(d for *_, d in stats) <= 40 and stats[-1][0] > 3 * stats[-1][2]:
                values = sorted({r[0] for s in goods for r in con.execute(f"select distinct {n}::varchar from {q(s.schema)}.{q(table)} where {n} is not null").fetchall()})
                if values:
                    make("accepted_values", table, c, values=tuple(values))
            if kind == "VARCHAR":
                lengths = ask(f"select min(length({n})), max(length({n})) from {{t}}", table)
                if len({x for pair in lengths for x in pair}) == 1 and lengths[0][0] and lengths[0][0] > 1:
                    make(LENGTH, table, c, value=lengths[0][0])
            if is_number(kind):
                low, high = min(r[0] or 0 for r in ask(f"select min({n}) from {{t}}", table)), max(r[0] or 0 for r in ask(f"select max({n}) from {{t}}", table))
                if low >= 0 and high > 0:
                    make(RANGE, table, c, min_value=0, max_value=round_up(float(high) * 1.5))
            if kind == "DATE":
                lag = [(s.today - r[0]).days for s, r in zip(goods, ask(f"select max({n}) from {{t}}", table), strict=True) if r[0]]
                if lag and min(lag) >= 0:
                    make(RECENCY, table, field=c, datepart="day", interval=max(lag) + 1)
                    for g in groups:
                        if g in cols:
                            each = max((s.today - con.execute(f"select min(m) from (select max({n}) as m from {q(s.schema)}.{q(table)} group by {q(g)})").fetchone()[0]).days for s in goods)
                            make(RECENCY, table, field=c, datepart="day", interval=each + 1, group_by_columns=(g,))
        for by in [(), *((g,) for g in groups if g in cols)]:
            extra = {"group_by": by} if by else {}
            for limit in (10, 25):
                make(CHANGE, table, max_percent=limit, **extra)
        plain = [c for c in cols if c != "file_date"]
        keyless = [c for c in plain if (table, c) not in ids]
        if len(keyless) < len(plain) and 2 <= len(keyless):
            # The same content under a new number: one row per case, day and kind.
            keys = tuple(c for c in keyless if c.endswith("_id") or cols[c] == "DATE" or c in ("meal_type", "kind"))
            if len(keys) >= 2:
                make(COMBO, table, combination_of_columns=keys)
    for parent, key in ids:
        for table, cols in columns.items():
            if table != parent and key in cols:
                make("relationships", table, key, to=parent, field=key)
    for table, cols in columns.items():
        for other, others in columns.items():
            if table == other:
                continue
            for c, kind in cols.items():
                if is_number(kind) and c in others and is_number(others[c]):
                    make(TOTAL, table, c, to=other, field=c)
                    for g in groups:
                        if g in cols and g in others:
                            make(TOTAL, table, c, to=other, field=c, by=(g,))
    return found


def cost_order(t: Test) -> tuple:
    return KINDS[t.kind][3], len(t.args), t.table, t.label
