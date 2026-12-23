"""dbt itself must agree with the runner on a clean load."""

from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from outcomes import sources

DBT = Path(__file__).resolve().parents[1] / "dbt"


def test_dbt_build_passes_on_a_clean_load(tmp_path, monkeypatch):
    db = tmp_path / "memory.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create schema raw")
    for name, frame in sources.load("none")[0].items():
        con.register("incoming", frame)
        con.execute(f"create table raw.{name} as select * from incoming")
        con.unregister("incoming")
    con.close()
    (tmp_path / "profiles.yml").write_text(
        f"student_outcomes:\n  target: ci\n  outputs:\n    ci:\n      type: duckdb\n      path: {db}\n")
    result = dbtRunner().invoke(["build", "--project-dir", str(DBT), "--profiles-dir", str(tmp_path),
                                 "--target-path", str(tmp_path / "target")])
    assert result.success, result.exception
