"""The warehouse: raw tables in DuckDB, then the SQL that dbt compiled, in dbt's own order."""

import json
from pathlib import Path

import duckdb
import numpy as np

DBT = Path(__file__).resolve().parents[2] / "dbt"
DTYPES = {"BIGINT": np.int64, "INTEGER": np.int32, "TIMESTAMP": "datetime64[us]"}
EVENT_COLUMNS = {
    "event_type": "VARCHAR", "user_id": "VARCHAR", "device_id": "VARCHAR", "time": "BIGINT",
    "insert_id": "VARCHAR", "event_properties": "VARCHAR", "server_upload_time": "BIGINT",
}
BILL_COLUMNS = {
    "report_id": "VARCHAR", "bill_id": "VARCHAR", "user_id": "VARCHAR", "product": "VARCHAR",
    "status": "VARCHAR", "amount_cents": "INTEGER", "bill_time": "TIMESTAMP", "reported_at": "TIMESTAMP",
}


def load_raw(db: duckdb.DuckDBPyConnection, events: list[dict], bills: list[dict]) -> None:
    db.execute("CREATE SCHEMA raw")
    for table, columns, rows in (("events", EVENT_COLUMNS, events), ("bills", BILL_COLUMNS, bills)):
        db.execute(f"CREATE TABLE raw.{table} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
        # Arrays are scanned in place; bound list parameters would cost far more memory.
        db.register("incoming", {c: np.array([row[c] for row in rows], dtype=DTYPES.get(t, object)) for c, t in columns.items()})
        db.execute(f"INSERT INTO raw.{table} SELECT {', '.join(columns)} FROM incoming")
        db.unregister("incoming")


def build(events: list[dict], bills: list[dict]) -> duckdb.DuckDBPyConnection:
    db = duckdb.connect(config={"memory_limit": "120MB", "threads": 1})
    # The compiled SQL names its tables "warehouse"."main".<model>.
    db.execute("ATTACH ':memory:' AS warehouse")
    db.execute("USE warehouse")
    load_raw(db, events, bills)
    for model in json.loads((DBT / "compiled" / "order.json").read_text()):
        db.execute(f'CREATE TABLE "{model}" AS\n' + (DBT / "compiled" / f"{model}.sql").read_text())
    return db


def leak_rows(db: duckdb.DuckDBPyConnection) -> int:
    return len(db.execute((DBT / "compiled" / "no_topic_or_address_for_analysts.sql").read_text()).fetchall())
