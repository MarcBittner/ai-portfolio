import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

HERE = Path(__file__).parent


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    with connect() as c:
        c.execute((HERE / "schema.sql").read_text())
