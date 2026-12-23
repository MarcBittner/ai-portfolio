"""Reads the tables dbt built. Read-only."""
import json
import os
from pathlib import Path

import duckdb

DBT = Path(os.environ.get("DBT_DIR", Path(__file__).resolve().parents[2] / "dbt"))


def path() -> str:
    return os.environ.get("WAREHOUSE_PATH", str(DBT / "warehouse.duckdb"))


def query(sql: str) -> list[dict]:
    with duckdb.connect(path(), read_only=True) as con:
        cur = con.execute(sql)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def risks() -> list[dict]:
    return query("select * from fct_account_health where risk <> 'steady' "
                 "order by risk, annual_value_usd desc, account_id")


def definitions() -> dict:
    row = query("select count(*) as seats, count(*) filter (where counted_by_login_90_days) as sales, "
                "count(*) filter (where counted_by_finished_7_days) as success, "
                "count(*) filter (where is_active) as agreed from dim_active_learner")[0]
    model = DBT / "models" / "dim_active_learner.sql"
    return {**row, "sql": model.read_text()}


def checks() -> dict:
    results = Path(os.environ.get("RUN_RESULTS", DBT / "target" / "run_results.json"))
    tests = [r for r in json.loads(results.read_text())["results"] if r["unique_id"].startswith("test.")]
    return {"passed": sum(r["status"] == "pass" for r in tests), "total": len(tests)}
