import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import pipeline

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


@contextmanager
def connect():
    """One transaction per request; the lock stops two visitors landing the same file at once."""
    url = os.environ.get("DATABASE_URL", "postgresql://localhost/claimgate")
    with psycopg.connect(url, row_factory=dict_row) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        yield conn


def reset() -> None:
    """The starting state: two files in, the mail-order file still outstanding."""
    with connect() as conn:
        conn.execute(SCHEMA)
        for feed in ("retail", "card"):
            pipeline.land(conn, feed)
