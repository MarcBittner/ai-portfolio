"""The demo keeps its changes in SQLite. The same schema and queries are run here on PostgreSQL."""

import os

import pytest

from claimtrace import store


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="no PostgreSQL given")
def test_schema_and_queries_run_unchanged_on_postgresql():
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("DROP TABLE IF EXISTS fact_change")
        db.execute(store.SCHEMA)
        row = ("visitor", "folder", 1, "refunded", None, "1.00", "changed", "You", "2027-01-01T00:00:00Z")
        db.execute(store.INSERT.replace("?", "%s"), row)
        assert db.execute(store.SELECT.replace("?", "%s"), ("visitor", "folder")).fetchall()[0][0] == 1
        db.execute(store.DELETE.replace("?", "%s"), ("visitor",))
        db.rollback()
