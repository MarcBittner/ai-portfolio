"""The bank's tables in DuckDB, made once at start from the same model files dbt builds, then opened read only."""

import functools
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
MODELS = ("loan_month", "property", "main_property", "metricflow_time_spine")


@functools.cache
def _connection() -> duckdb.DuckDBPyConnection:
    # Borrower names and addresses are never loaded, so no query can return them.
    with tempfile.TemporaryDirectory() as temp:
        path = str(Path(temp) / "bank.duckdb")
        with duckdb.connect(path) as build:
            for name in MODELS:
                sql = (ROOT / "dbt" / "models" / f"{name}.sql").read_text()
                sql = sql.replace('{{ var("data") }}', str(ROOT / "data"))
                sql = sql.replace("{{ ref('property') }}", "property")
                build.execute(f"create table {name} as {sql}")
        return duckdb.connect(path, read_only=True, config={
            "enable_external_access": "false", "memory_limit": "96MB", "threads": 1})


def cursor() -> duckdb.DuckDBPyConnection:
    return _connection().cursor()


def rows(sql: str, parameters: list | None = None) -> list[dict]:
    with cursor() as cur:
        result = cur.execute(sql, parameters or [])
        names = [column[0] for column in result.description]
        return [dict(zip(names, row, strict=True)) for row in result.fetchall()]
