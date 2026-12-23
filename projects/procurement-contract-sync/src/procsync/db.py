import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def migrate() -> None:
    with connect() as c:
        c.execute(SCHEMA)


@contextmanager
def tenant(tenant_id: str) -> Iterator[psycopg.Connection]:
    """One transaction that can only see one customer's rows. The database enforces it, not the queries."""
    with connect() as c:
        c.execute("SET LOCAL ROLE procsync_api")
        c.execute("SELECT set_config('app.tenant', %s, true)", (tenant_id,))
        yield c
