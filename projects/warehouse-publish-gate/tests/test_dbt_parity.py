"""The app's small runner and dbt itself must agree on the same files and the same warehouse."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from pubgate.platform import Platform, dbt_dir


@pytest.mark.parametrize("bad", [False, True])
def test_dbt_agrees(tmp_path, bad):
    p = Platform()
    if bad:
        p.bad_rows()
        p.sync()
        p.build()
    path = tmp_path / "warehouse.duckdb"
    p.wh.execute(f"attach '{path}' as ci")
    p.wh.execute("create schema ci.raw")
    for table in ("creators", "campaigns", "posts", "orders"):
        p.wh.execute(f"create table ci.raw.{table} as select * from memory.raw.{table}")
    p.wh.execute("detach ci")
    dbt = Path(sys.executable).parent / "dbt"
    run = subprocess.run(
        [str(dbt), "build", "--project-dir", str(dbt_dir()), "--profiles-dir", str(dbt_dir()),
         "--target-path", str(tmp_path / "target"), "--log-path", str(tmp_path / "logs")],
        check=False,
        env={**os.environ, "WAREHOUSE_PATH": str(path), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
        capture_output=True, text=True, cwd=tmp_path,
    )
    # dbt skips the reconciliation test once an upstream test fails, so only the column tests are compared then.
    ours_failed = sum(bool(t["failures"]) for t in p.tests if t["test"] not in p.project.singular)
    assert (run.returncode != 0) == bad, run.stdout
    if bad:
        assert f"ERROR={ours_failed} " in run.stdout, run.stdout
    else:
        assert f"PASS={len(p.tests) + len(p.project.order)} " in run.stdout, run.stdout
        with duckdb.connect(str(path), read_only=True) as built:
            theirs = built.execute("select * from main_marts.campaign_performance order by campaign_id").fetchall()
        ours = p.wh.execute("select * from published.campaign_performance order by campaign_id").fetchall()
        assert theirs == ours
