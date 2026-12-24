"""The project the desk writes is built by dbt itself, on a DuckDB file with the same silver tables."""

import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
from test_desk import GOOD, notices

from metricgap import dbt_project
from metricgap.desk import Desk
from metricgap.engine import TABLES


def run(folder, files):
    for f in files:
        path = folder / f["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f["text"])
    subprocess.run([Path(sys.executable).parent / "dbt", "build", "--profiles-dir", "."], cwd=folder,
                   env={**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}, capture_output=True, timeout=120)
    results = json.loads((folder / "target" / "run_results.json").read_text())["results"]
    return {r["unique_id"].split(".")[2]: r["status"] for r in results}


@pytest.fixture(scope="module")
def desk():
    return Desk()


def warehouse(desk, folder):
    db = duckdb.connect(str(folder / "warehouse.duckdb"))
    db.execute("CREATE SCHEMA silver")
    for table, columns in TABLES.items():
        db.execute(f"CREATE TABLE silver.{table} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
        rows = desk.engine.rows(f"SELECT * FROM silver.{table}")
        arrays = [[str(v) for v in column] for column in zip(*rows, strict=True)]
        db.execute(f"INSERT INTO silver.{table} SELECT {', '.join(f'unnest(?::VARCHAR[])::{t}' for t in columns.values())}", arrays)
    return db


def test_dbt_builds_the_project_and_gets_the_same_numbers(desk, tmp_path):
    warehouse(desk, tmp_path).close()
    status = run(tmp_path, desk.project(GOOD, notices(desk))["files"])
    assert set(status.values()) <= {"success", "pass", "no-op"}  # exposures are listed and not run
    assert {"gold_benefit_use_member", "gold_benefit_use_plan", "matches_settled_numbers"} <= set(status)
    built = dict(duckdb.connect(str(tmp_path / "warehouse.duckdb")).execute(
        "SELECT plan_id, benefit_use_pct FROM gold.gold_benefit_use_plan").fetchall())
    assert built == pytest.approx(desk.engine.measure(desk.definition(GOOD)).plans)


def test_dbt_stops_a_definition_that_counts_members_twice(desk, tmp_path):
    """The desk's own gate refuses this one, so it is written behind the gate's back."""
    answers = {**GOOD, "join.coverage.on": "scorecard"}
    warehouse(desk, tmp_path).close()
    status = run(tmp_path, dbt_project.build(desk, desk.definition(answers), answers)["files"])
    assert status["unique_gold_benefit_use_member_member_id"] == "fail"
