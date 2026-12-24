"""The nightly run: load, check the contract, build the dbt models, test them, publish or hold."""

import json
from functools import lru_cache
from pathlib import Path

import duckdb

from caregate import feeds

PLAN = Path(__file__).with_name("plan.json")
TASKS = ["extract_feeds", "check_contracts", "dbt_run", "dbt_test", "publish"]
MARTS = ["dim_patient", "advocate_caseload"]


@lru_cache(maxsize=1)
def plan() -> dict:
    return json.loads(PLAN.read_text())


def connect(path: str) -> duckdb.DuckDBPyConnection:
    """The dbt SQL names relations as warehouse.<schema>.<table>."""
    con = duckdb.connect()
    con.execute("ATTACH '" + str(path).replace("'", "''") + "' AS warehouse")
    return con


def extract_feeds(con, data: dict) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS warehouse.raw")
    for table in feeds.CONTRACT:
        rows = data[table]
        columns = list(rows[0])
        con.execute(f"CREATE OR REPLACE TABLE warehouse.raw.{table} ({', '.join(f'{c} VARCHAR' for c in columns)})")
        marks = "(" + ", ".join("?" * len(columns)) + ")"
        con.execute(
            f"INSERT INTO warehouse.raw.{table} VALUES {', '.join([marks] * len(rows))}",
            [str(row[c]) for row in rows for c in columns],
        )
    con.execute(
        "CREATE OR REPLACE TABLE warehouse.raw.batch_meta AS SELECT ?::DATE AS batch_date, ? AS previous_visits",
        [data["batch_date"], data["previous_visits"]],
    )


def check_contracts(con) -> list[dict]:
    breaks = []
    for table, expected in feeds.CONTRACT.items():
        got = [r[0] for r in con.execute(f"DESCRIBE warehouse.raw.{table}").fetchall()]
        missing = sorted(set(expected) - set(got))
        unexpected = sorted(set(got) - set(expected))
        if missing or unexpected:
            breaks.append({"feed": table, "missing": missing, "unexpected": unexpected})
    return breaks


def dbt_run(con) -> list[str]:
    for model in plan()["models"]:
        con.execute(f"CREATE OR REPLACE TABLE {model['relation']} AS {model['sql']}")
    return [m["name"] for m in plan()["models"]]


def dbt_test(con) -> list[dict]:
    results = []
    for test in plan()["tests"]:
        cursor = con.execute(test["sql"])
        columns = [c[0] for c in cursor.description]
        rows = cursor.fetchall()
        results.append(
            {
                "name": test["name"],
                "passed": not rows,
                "failures": len(rows),
                "sample": [{c: str(v) for c, v in zip(columns, row)} for row in rows[:3]],
            }
        )
    return results


def publish(con) -> dict:
    out = {}
    for mart in MARTS:
        cursor = con.execute(f"SELECT * FROM warehouse.main.{mart} ORDER BY ALL")
        columns = [c[0] for c in cursor.description]
        out[mart] = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return out


def run(batch: str, note: str = "") -> dict:
    """One nightly run in a throwaway warehouse. `published` is None when the night is held."""
    data = feeds.build(batch, note)
    con = connect(":memory:")
    try:
        return _run(con, data)
    finally:
        con.close()


def _run(con, data: dict) -> dict:
    tasks = {name: {"state": "upstream_failed", "detail": "did not run"} for name in TASKS}
    result = {"tasks": tasks, "contract_breaks": [], "tests": [], "published": None, "batch_date": data["batch_date"]}

    extract_feeds(con, data)
    tasks["extract_feeds"] = {"state": "success", "detail": f"{len(data['patients'])} patients, {len(data['visits'])} visits"}

    result["contract_breaks"] = check_contracts(con)
    if result["contract_breaks"]:
        tasks["check_contracts"] = {"state": "failed", "detail": "a feed does not match its agreed columns"}
        return result
    tasks["check_contracts"] = {"state": "success", "detail": "columns match"}

    tasks["dbt_run"] = {"state": "success", "detail": f"{len(dbt_run(con))} models"}

    result["tests"] = dbt_test(con)
    failed = [t for t in result["tests"] if not t["passed"]]
    if failed:
        tasks["dbt_test"] = {"state": "failed", "detail": f"{len(failed)} of {len(result['tests'])} tests failed"}
        return result
    tasks["dbt_test"] = {"state": "success", "detail": f"{len(result['tests'])} tests passed"}

    result["published"] = publish(con)
    tasks["publish"] = {"state": "success", "detail": "data API now serves this night"}
    return result


@lru_cache(maxsize=1)
def last_good() -> dict:
    con = connect(":memory:")
    try:
        result = _run(con, feeds.build("clean", batch_date=feeds.LAST_GOOD))
    finally:
        con.close()
    if result["published"] is None:
        raise RuntimeError("the baseline night did not publish")
    return result["published"]
