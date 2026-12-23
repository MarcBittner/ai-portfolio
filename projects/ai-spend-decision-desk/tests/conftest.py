import os
import subprocess
from pathlib import Path

import pytest

DBT = Path(__file__).resolve().parents[1] / "dbt"


@pytest.fixture(scope="session", autouse=True)
def warehouse(tmp_path_factory):
    out = tmp_path_factory.mktemp("dbt")
    os.environ["DESK_DB"] = str(out / "warehouse.duckdb")
    subprocess.run(
        ["dbt", "build", "--profiles-dir", ".", "--target-path", str(out / "target"), "--log-path", str(out / "logs")],
        cwd=DBT, check=True,
    )
