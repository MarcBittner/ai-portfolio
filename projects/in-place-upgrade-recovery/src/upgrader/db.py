import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


def url() -> str:
    return os.environ["DATABASE_URL"]


def connect() -> psycopg.Connection:
    """The customer's administrator."""
    return psycopg.connect(url(), row_factory=dict_row)


def become(conn: psycopg.Connection, env: str) -> None:
    conn.execute(f"SET ROLE product_{env}")
    conn.commit()


@contextmanager
def product(env: str) -> Iterator[psycopg.Connection]:
    """The product, with only the rights the customer gave it."""
    with connect() as conn:
        become(conn, env)
        yield conn
