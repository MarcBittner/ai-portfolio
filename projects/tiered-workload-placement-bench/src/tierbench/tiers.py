"""Three real engines over the same synthetic decision log.

system of record: SQLite, row store with B-tree indexes
serving tier:     DuckDB, columnar table held in memory
batch tier:       DuckDB over a Parquet file, one thread, nothing cached
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import duckdb

ROWS = int(os.environ.get("TIERBENCH_ROWS", "250000"))
TENANTS = 200
FEATURES = 8
FCOLS = ", ".join(f"f{i}" for i in range(1, FEATURES + 1))


def _generate(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("SELECT setseed(0.42)")
    feats = ", ".join(f"round(random() * 100, 3) AS f{i}" for i in range(1, FEATURES + 1))
    con.execute(f"""
        CREATE TABLE events AS SELECT
          i AS id,
          1 + CAST(floor(random() * {TENANTS}) AS INTEGER) AS tenant,
          TIMESTAMP '2026-11-01 00:00:00' + to_seconds(CAST(floor(random() * 30 * 86400) AS BIGINT)) AS ts,
          round(exp(random() * 6), 2) AS amount,
          ['approve', 'approve', 'approve', 'review', 'decline'][1 + CAST(floor(random() * 5) AS INTEGER)] AS decision,
          chr(65 + CAST(floor(random() * 12) AS INTEGER)) AS country,
          round(random(), 4) AS score,
          {feats}
        FROM range(1, {ROWS + 1}) t(i)
    """)  # noqa: E501


class Tiers:
    def __init__(self, directory: str | None = None) -> None:
        self.dir = Path(directory or os.environ.get("TIERBENCH_DIR") or tempfile.mkdtemp())
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sqlite_path = self.dir / "sor.db"
        self.parquet = self.dir / "events.parquet"
        self.serving = duckdb.connect(":memory:")
        self.build()

    def build(self) -> None:
        _generate(self.serving)
        self.serving.execute(f"COPY events TO '{self.parquet}' (FORMAT parquet, COMPRESSION zstd)")
        self.sqlite_path.unlink(missing_ok=True)
        lite = sqlite3.connect(self.sqlite_path)
        cols = f"id INTEGER PRIMARY KEY, tenant INT, ts TEXT, amount REAL, decision TEXT, " \
               f"country TEXT, score REAL, {', '.join(f'f{i} REAL' for i in range(1, FEATURES + 1))}"
        lite.execute(f"CREATE TABLE events ({cols})")
        rows = self.serving.execute(
            "SELECT id, tenant, CAST(ts AS VARCHAR), amount, decision, country, score, "
            f"{FCOLS} FROM events").fetchall()
        lite.executemany(f"INSERT INTO events VALUES ({','.join('?' * (7 + FEATURES))})", rows)
        lite.execute("CREATE INDEX ix_tenant_ts ON events (tenant, ts)")
        lite.commit()
        lite.close()

    def connect(self, tier: str):
        """A fresh connection per call so threads never share one."""
        if tier == "sor":
            return _Lite(sqlite3.connect(self.sqlite_path, check_same_thread=False))
        if tier == "serving":
            return _Duck(self.serving.cursor())
        con = duckdb.connect(":memory:")
        con.execute("SET threads TO 1")
        con.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{self.parquet}')")
        return _Duck(con)


class _Lite:
    def __init__(self, con: sqlite3.Connection) -> None:
        self.con = con

    def run(self, sql: str, params: tuple = ()):
        return self.con.execute(sql, params).fetchall()


class _Duck:
    def __init__(self, con: duckdb.DuckDBPyConnection) -> None:
        self.con = con

    def run(self, sql: str, params: tuple = ()):
        return self.con.execute(sql, list(params)).fetchall()
