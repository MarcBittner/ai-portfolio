"""dbt builds the same project from the same source rows; every row of every layer must agree with the app's."""
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from guestcheck import engine
from guestcheck import warehouse as wh_module

LAYERS = ("bronze.bronze_ticket_lines", "silver.silver_ticket_sales", "silver.silver_guests",
          "gold.gold_tickets_sold", "gold.gold_returning_guests", "gold.gold_guest_sales")


@pytest.mark.parametrize("choice", ["delete", "code", "cut"])
def test_dbt_gives_the_same_rows(choice, tmp_path):
    got = engine.run("R-2027-013", choice)
    target = tmp_path / "dbt.duckdb"
    con = duckdb.connect(str(target))
    rows = {(s, t): got.wh.records(f"select * from {s}.{t}") for s, t in wh_module.sources()}
    wh_module.create_sources(con, rows)
    con.close()
    dbt = Path(sys.executable).parent / "dbt"
    env = {"GUEST_DB": str(target), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path),
           "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    project = tmp_path / "project"
    shutil.copytree(wh_module.DBT, project)
    run = subprocess.run([str(dbt), "build", "--project-dir", str(project), "--profiles-dir", str(project),
                          "--vars", f"{{list_key: {wh_module.LIST_KEY}}}"],
                         env=env, capture_output=True, text=True, timeout=240, cwd=tmp_path, check=False)
    assert run.returncode == 0, run.stdout[-4000:]
    con = duckdb.connect(str(target), read_only=True)
    for table in LAYERS:
        theirs = sorted(map(repr, con.execute(f"select * from {table}").fetchall()))
        ours = sorted(map(repr, got.wh.rows(f"select * from {table}")))
        assert theirs == ours, table
        assert theirs
