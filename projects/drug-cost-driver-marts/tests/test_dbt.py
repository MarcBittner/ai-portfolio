"""dbt builds the same models on the same landed files and runs their tests."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from drugcost import pipeline

pytest.importorskip("dbt.adapters.duckdb")


def test_dbt_build_matches_the_page(tmp_path):
    page = pipeline.Run()
    page.run()
    bad = page.clean_checks[2]["holdable"][0]
    page.hold(bad["ndc"], bad["effective_date"], "package price")

    path = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(path)) as con:
        pipeline.land_files(con)
        con.execute("insert into price_holds values (?, ?, 'package price')", [bad["ndc"], bad["effective_date"]])
    dbt = Path(sys.executable).parent / "dbt"
    out = subprocess.run(
        [str(dbt), "build", "--project-dir", str(pipeline.DBT), "--profiles-dir", str(pipeline.DBT),
         "--target-path", str(tmp_path / "target"), "--log-path", str(tmp_path / "logs")],
        env={**os.environ, "DUCKDB_PATH": str(path)}, capture_output=True, text=True, check=False,
    )
    assert out.returncode == 0, out.stdout[-3000:]
    with duckdb.connect(str(path)) as con:
        sql = "select drug_name, round(price_effect, 2), round(mix_effect, 2), round(volume_effect, 2) from mart_cost_drivers order by 1"
        assert con.execute(sql).fetchall() == page.con.execute(sql).fetchall()
