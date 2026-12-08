"""A small deterministic query-plan analyzer with a PostgreSQL-flavoured cost model.

It is not a database: it estimates, from table statistics, which access path a planner
would pick for an equality-filter / ORDER BY / LIMIT query, and what a hypothetical index
would change. Model-proposed indexes are accepted only if this analysis agrees.
"""

from __future__ import annotations

import math

from dbra.fleet import QUERIES, TABLES

PAGE_BYTES = 8192
RANDOM_FETCH = 1.5
SORT_FACTOR = 0.01
MAX_INDEXES_BEFORE_WARNING = 6


class PlanError(ValueError):
    pass


def _sel(table: dict, cols: list[str]) -> float:
    s = 1.0
    for c in cols:
        s /= table["n_distinct"][c]
    return s


def plan(table_name: str, query: dict, extra_index: list[str] | None = None) -> dict:
    t = TABLES[table_name]
    rows = t["rows"]
    eq, order_by, limit = query["eq"], query["order_by"], query["limit"]
    sel = _sel(t, eq)
    best = {"node": "Seq Scan", "index": None,
            "cost": rows * t["row_bytes"] / PAGE_BYTES + 0.01 * rows,
            "est_rows": max(1, round(rows * sel)), "sort": bool(order_by)}
    indexes = [(i["name"], i["cols"]) for i in t["indexes"]]
    if extra_index:
        indexes.append(("hypothetical", extra_index))
    for name, cols in indexes:
        prefix = []
        for c in cols:
            if c in eq and c not in prefix:
                prefix.append(c)
            else:
                break
        if prefix:
            match = max(1.0, rows * _sel(t, prefix))
            ordered = len(cols) > len(prefix) and cols[len(prefix)] == order_by and \
                len(prefix) == len(eq)
            if ordered:
                fetched = min(match, limit)
                cost = math.log2(rows) + fetched * RANDOM_FETCH
            else:
                cost = math.log2(rows) + match * RANDOM_FETCH
                if order_by:
                    cost += match * math.log2(max(2.0, match)) * SORT_FACTOR
            node = "Index Scan" if ordered or not order_by else "Index Scan + Sort"
            cand = {"node": node, "index": name, "cost": cost,
                    "est_rows": round(match), "sort": not ordered and bool(order_by)}
        elif order_by and cols[0] == order_by and limit:
            scanned = min(float(rows), limit / max(sel, 1e-12))
            cand = {"node": "Index Scan Backward + Filter", "index": name,
                    "cost": scanned * RANDOM_FETCH, "est_rows": round(scanned), "sort": False}
        else:
            continue
        if cand["cost"] < best["cost"]:
            best = cand
    return {**best, "cost": round(best["cost"], 1)}


def candidate_indexes(table_name: str, query: dict) -> list[list[str]]:
    t = TABLES[table_name]
    eq = sorted(query["eq"], key=lambda c: -t["n_distinct"][c])
    out = [eq]
    if query["order_by"] and query["order_by"] not in eq:
        out.append([*eq, query["order_by"]])
    return out


def covered(table_name: str, cols: list[str]) -> str | None:
    for i in TABLES[table_name]["indexes"]:
        if i["cols"][:len(cols)] == cols:
            return i["name"]
    return None


def evaluate_index(table_name: str, query: dict, cols: list[str]) -> dict:
    t = TABLES[table_name]
    bad = [c for c in cols if c not in t["n_distinct"]]
    if not cols or bad:
        raise PlanError(f"unknown column(s) for {table_name}: {bad or cols}")
    before = plan(table_name, query)
    after = plan(table_name, query, cols)
    return {"columns": cols, "before": before, "after": after,
            "gain": round(before["cost"] / max(after["cost"], 0.001), 1),
            "uses_index": after["index"] == "hypothetical",
            "already_covered_by": covered(table_name, cols),
            "write_warning": len(t["indexes"]) >= MAX_INDEXES_BEFORE_WARNING}


def recommend(fingerprint: str) -> dict:
    q = QUERIES[fingerprint]
    best = None
    for cols in candidate_indexes(q["table"], q):
        r = evaluate_index(q["table"], q, cols)
        if best is None or r["after"]["cost"] < best["after"]["cost"]:
            best = r
    return {"fingerprint": fingerprint, "table": q["table"], "sql": q["sql"], **best}


def ddl(table: str, cols: list[str]) -> str:
    name = f"idx_{table}_{'_'.join(cols)}"
    return f"CREATE INDEX CONCURRENTLY {name} ON {table} ({', '.join(cols)});"
