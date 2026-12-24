"""Run the mapping row by row as Informatica would, run the converted SQL, compare the two."""
import re
from collections import Counter

import duckdb

from . import expr
from .convert import AGG
from .data import LOOKUPS, NUMBERS, SOURCES, TEXT
from .mapping import Mapping


def expected(m: Mapping, data: list) -> list:
    rows = [dict(r) for r in data]
    for kind, cfg in m.steps:
        if kind == "Lookup Procedure":
            table = LOOKUPS[cfg["table"]]
            returns = cfg["returns"].split(",")
            for r in rows:
                hits = [x for x in table["rows"] if r[cfg["on"]] is not None and x[table["key"]] == r[cfg["on"]]]
                hits.sort(key=lambda x: (x[cfg["order"]] is None, x[cfg["order"]]))
                r.update({c: hits[0][c] if hits else None for c in returns})
        elif kind == "Filter":
            node = expr.parse(cfg["condition"])
            rows = [r for r in rows if expr.run(node, r, TEXT)]
        elif kind == "Sorter":
            rows.sort(key=lambda r: tuple((r[k] is None, r[k]) for k in cfg["keys"].split(",")))
        elif kind == "Aggregator":
            group = cfg["group"].split(",")
            groups: dict = {}
            for r in rows:
                groups.setdefault(tuple(r[g] for g in group), []).append(r)
            out = []
            for key, members in groups.items():
                row = dict(zip(group, key))
                for port, text in cfg["ports"]:
                    a = AGG.fullmatch(text)
                    if not a:
                        row[port] = members[-1][text]
                        continue
                    values = [x[a[2]] for x in members if x[a[2]] is not None]
                    if a[1] == "COUNT":
                        row[port] = len(values)
                    elif not values:
                        row[port] = None
                    elif a[1] == "AVG":
                        row[port] = sum(values) / len(values)
                    else:
                        row[port] = {"SUM": sum, "MIN": min, "MAX": max}[a[1]](values)
                out.append(row)
            rows = out
        elif kind in ("Expression", "Update Strategy"):
            rows = [{port: _port(text, r) for port, text in cfg["ports"]} for r in rows]
    return rows


def _port(text: str, row: dict):
    found = re.fullmatch(r"REPLACESTR\(0, (\w+), '-', ' ', ''\)", text)
    if found:
        value = row[found[1]]
        return None if value is None else value.replace("-", "").replace(" ", "")
    try:
        return expr.run(expr.parse(text), row, TEXT)
    except expr.Unsupported:
        raise ValueError("the demo has no reference behaviour for this function, so it cannot sign it off") from None


def actual(m: Mapping, select: str) -> list:
    con = duckdb.connect(config={"enable_external_access": False, "memory_limit": "64MB", "threads": 1})
    try:
        con.execute("CREATE MACRO iff(c, a, b) AS CASE WHEN c THEN a ELSE b END")
        _load(con, m.source, m.columns, SOURCES.get(m.pattern, []))
        for name, table in LOOKUPS.items():
            _load(con, name, list(table["rows"][0]), table["rows"])
        cursor = con.execute(select)
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, r)) for r in cursor.fetchall()]
    except duckdb.Error as ex:
        raise ValueError(f"the SQL did not run: {str(ex).splitlines()[0]}") from None
    finally:
        con.close()


def _load(con, table: str, columns: list, data: list) -> None:
    kinds = ", ".join(f"{c} {'BIGINT' if c in NUMBERS else 'VARCHAR'}" for c in columns)
    con.execute(f"CREATE TABLE {table} ({kinds})")
    if data:
        con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' for _ in columns)})",
                        [[r[c] for c in columns] for r in data])


def _norm(row: dict) -> tuple:
    return tuple(sorted((k.upper(), round(float(v), 4) if isinstance(v, float) else v) for k, v in row.items()))


def compare(m: Mapping, select: str) -> dict:
    data = SOURCES.get(m.pattern)
    if data is None or not set(m.columns) <= set(data[0]):
        raise ValueError("no sample rows for these source fields")
    want = expected(m, data)
    got = actual(m, select)
    wanted, gotten = Counter(map(_norm, want)), Counter(map(_norm, got))
    missing = [dict(r) for r in (wanted - gotten).elements()]
    extra = [dict(r) for r in (gotten - wanted).elements()]
    return {"passed": not missing and not extra, "source_rows": len(data), "informatica_rows": len(want),
            "snowflake_rows": len(got), "only_informatica": missing, "only_snowflake": extra}
