"""Row level security: one city never reads or writes another's rows."""

import psycopg
import pytest

from citygate import db, release

COUNT = "SELECT count(*) AS n FROM chunks"


@pytest.fixture
def built(pool, cities, space):
    with pool.connection() as conn:
        for key in ("quillmoor", "brackenford"):
            release.build(conn, space, 1, cities[key], cities[key].settings)
    return space


def count(conn, sql=COUNT, *args):
    return conn.execute(sql, args).fetchone()["n"]


def test_the_app_role_owns_nothing_and_cannot_bypass_the_rule(pool):
    with pool.connection() as conn:
        role = conn.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user").fetchone()
        owner = conn.execute("SELECT tableowner FROM pg_tables WHERE tablename = 'chunks'").fetchone()
        user = conn.execute("SELECT current_user AS u").fetchone()["u"]
    assert role == {"rolsuper": False, "rolbypassrls": False}
    assert owner["tableowner"] != user


def test_a_query_with_no_city_filter_reads_only_the_city_of_the_transaction(pool, built):
    with pool.connection() as conn, conn.transaction():
        db.scope(conn, built, "quillmoor")
        rows = conn.execute("SELECT DISTINCT city FROM chunks").fetchall()
    assert rows == [{"city": "quillmoor"}]


def test_asking_for_another_city_by_name_returns_nothing(pool, built):
    with pool.connection() as conn, conn.transaction():
        db.scope(conn, built, "quillmoor")
        assert count(conn, COUNT + " WHERE city = %s", "brackenford") == 0


def test_a_forged_city_or_visitor_sees_nothing(pool, built):
    for space, city in ((built, "quillmoor' OR '1'='1"), (built, "nowhere"), ("f" * 24, "quillmoor"), (built, "")):
        with pool.connection() as conn, conn.transaction():
            db.scope(conn, space, city)
            assert count(conn) == 0, (space, city)


def test_a_row_for_another_city_cannot_be_written(pool, built):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), pool.connection() as conn, conn.transaction():
        db.scope(conn, built, "quillmoor")
        conn.execute(
            "INSERT INTO chunks (space, version, city, section, title, body, superseded, embedding) "
            "SELECT space, version, 'brackenford', section, title, body, superseded, embedding FROM chunks LIMIT 1"
        )


def test_a_pooled_connection_forgets_the_city_it_served_before(pool, built):
    with pool.connection() as conn, conn.transaction():
        db.scope(conn, built, "quillmoor")
        first = conn.execute("SELECT pg_backend_pid() AS pid").fetchone()["pid"]
        assert count(conn) > 0
    with pool.connection() as conn, conn.transaction():
        assert conn.execute("SELECT pg_backend_pid() AS pid").fetchone()["pid"] == first
        assert count(conn) == 0
