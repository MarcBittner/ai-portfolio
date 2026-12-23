"""The app's small runner and dbt itself must agree on the same files and the same warehouse."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from onerevenue.data import SCHEMA
from onerevenue.warehouse import Warehouse, dbt_dir


@pytest.mark.parametrize("fault", [None, "erp_resend"])
def test_dbt_agrees(tmp_path, fault):
    w = Warehouse()
    if fault:
        w.break_feed(fault)
    path = tmp_path / "warehouse.duckdb"
    w.wh.execute(f"attach '{path}' as ci")
    w.wh.execute("create schema ci.raw")
    for table in SCHEMA:
        w.wh.execute(f"create table ci.raw.{table} as select * from memory.raw.{table}")
    w.wh.execute("detach ci")
    run = subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "build", "--project-dir", str(dbt_dir()),
         "--profiles-dir", str(dbt_dir()), "--target-path", str(tmp_path / "target"),
         "--log-path", str(tmp_path / "logs")],
        check=False,
        env={**os.environ, "WAREHOUSE_PATH": str(path), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
        capture_output=True, text=True, cwd=tmp_path,
    )
    if fault:
        assert run.returncode != 0 and "unique_stg_erp_invoices_invoice_id" in run.stdout, run.stdout
        return
    assert run.returncode == 0, run.stdout
    assert f"PASS={len(w.tests) + len(w.project.order)} " in run.stdout, run.stdout
    with duckdb.connect(str(path), read_only=True) as built:
        theirs = built.execute("select * from main.revenue_monthly order by 1, 2").fetchall()
    assert theirs == w.wh.execute("select * from published.revenue_monthly order by 1, 2").fetchall()
