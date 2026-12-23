import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
