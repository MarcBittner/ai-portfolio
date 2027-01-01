"""The made-up tables in a SQLite file, rebuilt at every start and read-only afterwards."""

import os
import sqlite3
import tempfile
from functools import lru_cache
from pathlib import Path

from . import data

INDEXES = (
    "CREATE INDEX blob_hash ON StorageBlobLogs(AuthenticationHash)",
    "CREATE INDEX blob_time ON StorageBlobLogs(TimeGenerated)",
    "CREATE INDEX file_key ON FileIndex(ObjectKey)",
)


@lru_cache(maxsize=1)
def path():
    target = Path(tempfile.gettempdir()) / f"breachdesk-{os.getpid()}.db"
    target.unlink(missing_ok=True)
    con = sqlite3.connect(target)
    try:
        for table, rows in data.build().items():
            columns = list(rows[0])
            types = ", ".join(f"{c} {'INTEGER' if isinstance(rows[0][c], int) else 'TEXT'}" for c in columns)
            con.execute(f"CREATE TABLE {table} ({types})")
            marks = ", ".join("?" * len(columns))
            con.executemany(f"INSERT INTO {table} VALUES ({marks})", [[r[c] for c in columns] for r in rows])
        for statement in INDEXES:
            con.execute(statement)
        con.commit()
    finally:
        con.close()
    return target


def query(sql):
    con = sqlite3.connect(f"file:{path()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql)]
    finally:
        con.close()
