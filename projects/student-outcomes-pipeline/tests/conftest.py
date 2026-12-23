from pathlib import Path

import pytest
from dbt.cli.main import dbtRunner

from outcomes import pipeline

DBT = Path(__file__).resolve().parents[1] / "dbt"


@pytest.fixture(scope="session")
def manifest() -> dict:
    result = dbtRunner().invoke(["compile", "--project-dir", str(DBT), "--profiles-dir", str(DBT)])
    assert result.success, result.exception
    return pipeline.read_manifest()
