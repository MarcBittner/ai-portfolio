import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SQL_DIR = Path(__file__).parent / "sql"


def url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql:///postgres?host=/tmp")


def connect() -> psycopg.Connection:
    return psycopg.connect(url(), row_factory=dict_row)


def load(reset: bool = False) -> None:
    with connect() as conn:
        if reset:
            conn.execute("DROP SCHEMA IF EXISTS bi CASCADE")
        if conn.execute("SELECT to_regnamespace('bi') AS s").fetchone()["s"]:
            return
        for path in sorted(SQL_DIR.glob("*.sql")):
            conn.execute(path.read_text())


if __name__ == "__main__":
    load()
