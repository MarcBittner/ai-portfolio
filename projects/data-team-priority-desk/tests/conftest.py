import os
import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("dbt")
    shutil.copytree(PROJECT / "dbt", tmp / "dbt", ignore=shutil.ignore_patterns("target", "logs", "*.duckdb"))
    env = {**os.environ, "WAREHOUSE_PATH": str(tmp / "warehouse.duckdb")}
    subprocess.run(["dbt", "build", "--project-dir", ".", "--profiles-dir", "."], cwd=tmp / "dbt", env=env, check=True)
    os.environ["WAREHOUSE_PATH"] = env["WAREHOUSE_PATH"]
    os.environ["RUN_RESULTS"] = str(tmp / "dbt" / "target" / "run_results.json")
    os.environ.pop("LLM_GATEWAY_URL", None)
