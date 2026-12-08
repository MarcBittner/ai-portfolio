"""Proof by execution. A proposal (an index, a rewritten query, or both) is applied to a
scratch copy of the data and kept only if it returns the same rows as the original, passes
the SQL safety rules, and measurably reduces the work. The model never gets a shortcut
around this: the same checks run on the deterministic advisor's answer."""

from __future__ import annotations

import re
import sqlite3

from qtune import db
from qtune.cases import Case

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|attach|detach|pragma|create|vacuum"
                       r"|replace|load_extension)\b", re.I)
WHERE_OK = re.compile(r"^[a-z_]+ IS (NOT )?NULL$", re.I)
MIN_GAIN = 2.0

ROLLUP_ETL = ("CREATE TABLE daily_rollup AS SELECT substr(occurred_at,1,10) AS day, kind, "
              "ROUND(SUM(value), 1) AS total FROM habit_events GROUP BY 1, 2")


class Rejected(ValueError):
    pass


def work(con: sqlite3.Connection, sql: str, params: dict) -> tuple[list, int]:
    con.execute(sql, params).fetchall()
    steps = [0]

    def tick() -> int:
        steps[0] += 1
        return 0

    con.set_progress_handler(tick, 1)
    try:
        rows = con.execute(sql, params).fetchall()
    finally:
        con.set_progress_handler(None, 0)
    return rows, steps[0]


def plan_lines(con: sqlite3.Connection, sql: str, params: dict) -> list[str]:
    return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql, params)]


def _norm(rows: list) -> list:
    return [tuple(round(v, 3) if isinstance(v, float) else v for v in r) for r in rows]


def check_sql(sql: str) -> str:
    sql = sql.strip().rstrip(";").strip()
    if not sql.upper().startswith("SELECT"):
        raise Rejected("the rewrite is not a SELECT")
    if ";" in sql:
        raise Rejected("the rewrite has more than one statement")
    if "--" in sql or "/*" in sql:
        raise Rejected("the rewrite contains a comment")
    if m := FORBIDDEN.search(sql):
        raise Rejected(f"the rewrite uses a forbidden keyword ({m.group(1).lower()})")
    return sql


def check_index(con: sqlite3.Connection, table: str, index: dict) -> tuple[list[str], str]:
    cols = index.get("columns")
    if not isinstance(cols, list) or not cols or len(cols) > 4:
        raise Rejected("an index needs one to four columns")
    known = db.columns(con, table)
    bad = [c for c in cols if not isinstance(c, str) or c.lower() not in known]
    if bad:
        raise Rejected(f"unknown column {bad[0]!r} on {table}")
    where = (index.get("where") or "").strip()
    if where and not WHERE_OK.match(where):
        raise Rejected("a partial-index condition must be `column IS [NOT] NULL`")
    if where and where.split()[0].lower() not in known:
        raise Rejected(f"unknown column in the index condition: {where.split()[0]!r}")
    return [c.lower() for c in cols], where


def _scans(lines: list[str], table: str) -> bool:
    return any(re.match(rf"SCAN {table}\b", ln) and "INDEX" not in ln for ln in lines)


def verify(base: sqlite3.Connection, case: Case, proposal: dict) -> dict:
    index, rewrite = proposal.get("index"), proposal.get("rewrite_sql")
    if not index and not rewrite:
        raise Rejected("the proposal changes nothing")
    con = db.copy(base)
    params = dict(case.params)
    if case.cursor_sql:
        params.update(dict(zip(("after_ts", "after_id"),
                               con.execute(case.cursor_sql, case.params).fetchone(), strict=True)))
    rows0, work0 = work(con, case.sql, params)
    if not rows0:
        raise Rejected("the original query returns no rows, so equality proves nothing")
    plan0 = plan_lines(con, case.sql, params)
    ddl = None
    if index:
        cols, where = check_index(con, case.table, index)
        name = f"idx_{case.table}_{'_'.join(cols)}" + ("_partial" if where else "")
        desc = index.get("desc") or []
        desc = [desc] if isinstance(desc, str) else desc
        order = ", ".join(f"{c} DESC" if c in desc else c for c in cols)
        con.execute(f"CREATE INDEX {name} ON {case.table} ({order})"
                    + (f" WHERE {where}" if where else ""))
        ddl = {"name": name, "table": case.table, "columns": order, "where": where}
    sql = case.sql
    if rewrite:
        sql = check_sql(rewrite)
        if "daily_rollup" in sql:
            con.execute(ROLLUP_ETL)
    try:
        rows1, work1 = work(con, sql, params)
        plan1 = plan_lines(con, sql, params)
    except sqlite3.Error as exc:
        raise Rejected(f"the query does not run on the scratch copy: {exc}") from exc
    if _norm(rows1) != _norm(rows0):
        raise Rejected("it returns different rows than the original query")
    if ddl and not any(ddl["name"] in ln for ln in plan1):
        raise Rejected("the planner does not use the proposed index")
    gain = round(work0 / max(work1, 1), 1)
    if gain < MIN_GAIN:
        raise Rejected(f"it does not help: work changes by only {gain}x (need {MIN_GAIN}x)")
    if _scans(plan1, case.table):
        raise Rejected("the plan still scans the whole table")
    return {"accepted": True, "rows": len(rows1), "same_rows": True, "work_before": work0,
            "work_after": work1, "gain": gain, "plan_before": plan0, "plan_after": plan1,
            "index": ddl, "rewrite_sql": sql if rewrite else None,
            "rollup": "daily_rollup" in sql}
