import os

import psycopg
import pytest

from arrive import store


@pytest.fixture
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
        c.execute("SET synchronous_commit = off")
        store.reset_schema(c)
        yield c
