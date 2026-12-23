"""The pipeline's SQL runs on any engine with `load` and `query`: DuckDB here, Spark in spark_job."""

from typing import Protocol

import duckdb


class Engine(Protocol):
    def load(self, name: str, schema: dict[str, str], rows: list[dict]) -> None: ...
    def query(self, sql: str) -> list[dict]: ...


class DuckEngine:
    def __init__(self) -> None:
        self.db = duckdb.connect(config={"threads": 1, "memory_limit": "128MB"})

    def load(self, name: str, schema: dict[str, str], rows: list[dict]) -> None:
        columns = ", ".join(f"{column} {kind}" for column, kind in schema.items())
        self.db.execute(f"CREATE OR REPLACE TABLE {name} ({columns})")
        marks = "(" + ", ".join("?" * len(schema)) + ")"
        for start in range(0, len(rows), 500):
            chunk = rows[start : start + 500]
            self.db.execute(
                f"INSERT INTO {name} VALUES {', '.join([marks] * len(chunk))}",
                [row.get(column) for row in chunk for column in schema],
            )

    def query(self, sql: str) -> list[dict]:
        cursor = self.db.execute(sql.replace(" DIV ", " // "))
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
