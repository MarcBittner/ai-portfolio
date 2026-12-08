"""The deterministic advisor: reads the SQL, proposes the usual fix for each shape. The model
is asked for the same thing; whichever proposes, `verify` decides."""

from __future__ import annotations

import json
import re

from qtune import llm
from qtune.cases import Case
from qtune.db import tables

EQ = re.compile(r"\b(\w+)\s*=\s*:\w+")
FUNC_DATE = re.compile(r"date\((\w+)\)\s*=\s*:(\w+)", re.I)
ORDER = re.compile(r"ORDER BY\s+(\w+)\s+DESC", re.I)

SYSTEM = ('You tune PostgreSQL queries for a coaching app API. Reply with JSON only: '
          '{"index": {"columns": ["col1", "col2"], "where": null}, "rewrite_sql": null}. '
          '"where" may be "column IS NULL" for a partial index. "rewrite_sql" is optional: a '
          "SELECT with the same result and the same named parameters. Use only listed columns.")


def deterministic(case: Case) -> dict:
    sql = case.sql
    if "GROUP BY substr" in sql and "GROUP BY" in sql and "SUM(" in sql and "member" not in sql:
        return {"index": None, "rewrite_sql": (
            "SELECT day, total FROM daily_rollup WHERE kind = 'steps' "
            "AND day >= substr(:since, 1, 10) ORDER BY day")}
    if case.table not in ("habit_events", "coach_messages"):
        return {"index": None, "rewrite_sql": None}
    eq = [c for c in EQ.findall(sql.split("WHERE", 1)[1])]
    where = "read_at IS NULL" if "read_at IS NULL" in sql else None
    out = ORDER.search(sql)
    rewrite = None
    if m := FUNC_DATE.search(sql):
        col = m.group(1)
        rewrite = sql.replace(
            m.group(0), f"{col} >= :{m.group(2)} AND {col} < date(:{m.group(2)}, '+1 day')")
        return {"index": {"columns": [*eq, col]}, "rewrite_sql": rewrite}
    cols = list(dict.fromkeys(eq))
    if out and out.group(1) not in cols:
        cols.append(out.group(1))
    idx: dict = {"columns": cols, "where": where}
    if "OFFSET" in sql:
        idx["desc"] = [out.group(1), "id"] if out else None
        idx["columns"] = [*cols, "id"]
        rewrite = (
            "SELECT id, occurred_at, kind, value FROM habit_events WHERE member_id = :member "
            "AND (occurred_at, id) < (:after_ts, :after_id) "
            "ORDER BY occurred_at DESC, id DESC LIMIT :limit")
    elif where:
        idx["desc"] = out.group(1) if out else None
    return {"index": idx, "rewrite_sql": rewrite}


def prompt(con, case: Case) -> str:
    schema = "\n".join(f"{t}({', '.join(c)})" for t, c in tables(con).items())
    return f"Tables:\n{schema}\nExisting indexes: primary keys only.\nQuery:\n{case.sql}"


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the reply")
    d = json.loads(m.group(0))
    if not isinstance(d, dict):
        raise ValueError("the reply is not an object")
    idx = d.get("index")
    if idx is not None and not isinstance(idx, dict):
        raise ValueError("index must be an object")
    rw = d.get("rewrite_sql")
    if rw is not None and not isinstance(rw, str):
        raise ValueError("rewrite_sql must be text")
    return {"index": idx, "rewrite_sql": rw}


def ask_model(con, case: Case, visitor: str = "") -> dict:
    r = llm.chat(SYSTEM, prompt(con, case), visitor=visitor, max_tokens=160)
    return {"proposal": parse(r["text"]), "raw": r["text"], "tier": r["tier"],
            "model": r["model"], "label": r["label"]}


def migration_plan(index: dict | None, rollup: bool) -> list[dict]:
    steps: list[dict] = []
    if index:
        cols = index["columns"]
        w = f" WHERE {index['where']}" if index["where"] else ""
        steps += [
            {"step": "Set a lock timeout for the migration session",
             "sql": "SET lock_timeout = '3s';"},
            {"step": "Build the index without blocking writes (outside a transaction, so the "
                     "migration runner must not wrap it)",
             "sql": f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {index['name']} ON "
                    f"{index['table']} ({cols}){w};"},
            {"step": "Confirm the index is valid before any code depends on it",
             "sql": "SELECT indisvalid FROM pg_index "
                    f"WHERE indexrelid = '{index['name']}'::regclass;"},
        ]
    if rollup:
        steps.append({"step": "Backfill and refresh the rollup in the nightly ETL, then switch "
                              "the endpoint to read it", "sql": "REFRESH MATERIALIZED VIEW "
                              "CONCURRENTLY daily_rollup;"})
    steps.append({"step": "Roll the ECS service (rolling deploy, new tasks only after the "
                          "migration step succeeded)", "sql": None})
    if index:
        steps.append({"step": "Rollback if write latency rises",
                      "sql": f"DROP INDEX CONCURRENTLY IF EXISTS {index['name']};"})
    return steps
