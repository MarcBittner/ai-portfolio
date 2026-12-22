import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .seed import seed

SQL = Path(__file__).parent / "sql"


def query(name: str) -> str:
    return (SQL / f"{name}.sql").read_text()


@contextmanager
def transaction(write: bool = False):
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        if write:
            # Writers queue, so two commits cannot both take the same free hour.
            cur.execute("SELECT pg_advisory_xact_lock(1)")
        yield cur


# Children first, so the foreign keys hold while the rows go.
TABLES = ("displaced", "booking", "requirement", "request", "task_log", "step", "engineer")


def create_schema():
    with transaction(write=True) as cur:
        cur.execute(query("schema"))
        seed(cur)


def reset():
    """Deletes rows instead of dropping tables: DROP deadlocks against pages that are still reading."""
    with transaction(write=True) as cur:
        for table in TABLES:
            cur.execute(f"DELETE FROM {table}")
        for table in ("engineer", "request", "booking", "requirement"):
            cur.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), 1, false)", (table,))
        seed(cur)
