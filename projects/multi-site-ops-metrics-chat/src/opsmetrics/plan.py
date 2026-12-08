"""A plan is a small dict the model or the rules fill in. Code checks it against the semantic layer, then builds parameterised SQL."""

from __future__ import annotations

import sqlite3

from .data import MONTHS
from .semantic import DIMENSIONS, MAX_LIMIT, METRICS, STATE_CODES

KEYS = {"metric", "group_by", "state", "month", "order", "limit"}


def validate(raw: object) -> tuple[dict | None, str]:
    if not isinstance(raw, dict):
        return None, "plan is not an object"
    extra = set(raw) - KEYS
    if extra:
        return None, f"unknown keys: {', '.join(sorted(extra))}"
    metric = raw.get("metric")
    if metric not in METRICS:
        return None, f"metric {metric!r} is not in the semantic layer"
    group = raw.get("group_by")
    if group not in (None, *DIMENSIONS):
        return None, f"cannot group by {group!r}"
    state = raw.get("state")
    if state not in (None, *STATE_CODES):
        return None, f"unknown state {state!r}"
    month = raw.get("month")
    if month not in (None, *MONTHS):
        return None, f"no data for month {month!r}"
    order = raw.get("order") or "desc"
    if order not in ("asc", "desc"):
        return None, "order must be asc or desc"
    limit = raw.get("limit")
    if limit is None:
        limit = 5 if group == "practice" else MAX_LIMIT
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        return None, f"limit must be 1..{MAX_LIMIT}"
    return {"metric": metric, "group_by": group, "state": state, "month": month, "order": order, "limit": limit}, ""


def compile_sql(plan: dict) -> tuple[str, list]:
    expr = METRICS[plan["metric"]]["sql"]
    params: list = []
    where = []
    if plan["state"]:
        where.append("p.state = ?")
        params.append(plan["state"])
    if plan["month"]:
        where.append("f.month = ?")
        params.append(plan["month"])
    group = plan["group_by"]
    label = DIMENSIONS[group] if group else "'all practices'"
    sql = f"select {label} as label, {expr} as value from month_fact f join practice p on p.id = f.practice_id"
    if where:
        sql += " where " + " and ".join(where)
    if group:
        sql += f" group by {DIMENSIONS[group]}"
        sql += " order by label" if group == "month" else f" order by value {plan['order']}, label"
    sql += " limit ?"
    params.append(plan["limit"])
    return sql, params


def run(db: sqlite3.Connection, plan: dict) -> dict:
    sql, params = compile_sql(plan)
    rows = [{"label": r[0], "value": r[1]} for r in db.execute(sql, params)]
    meta = METRICS[plan["metric"]]
    return {"sql": sql, "params": params, "rows": rows, "kind": meta["kind"], "definition": meta["desc"]}


def fmt(value: float, kind: str) -> str:
    if kind == "pct":
        return f"{value * 100:.1f}%"
    if kind == "money":
        return f"${value:,.0f}"
    return f"{value:,.0f}"
