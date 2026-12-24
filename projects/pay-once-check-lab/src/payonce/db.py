import os
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


def open_pool() -> ConnectionPool:
    pool = ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=2,
        max_size=20,
        timeout=15,
        kwargs={"row_factory": dict_row, "autocommit": True},
        open=True,
    )
    with pool.connection() as c, c.transaction():
        c.execute("SELECT pg_advisory_xact_lock(156)")
        c.execute(SCHEMA)
    return pool


def tidy(pool: ConnectionPool) -> None:
    """Visitors leave nothing behind for long."""
    with pool.connection() as c:
        c.execute("DELETE FROM checks WHERE created_at < now() - interval '2 hours'")
        c.execute("DELETE FROM plain_checks WHERE created_at < now() - interval '2 hours'")
        c.execute("DELETE FROM bank_transfers WHERE created_at < now() - interval '2 hours'")
