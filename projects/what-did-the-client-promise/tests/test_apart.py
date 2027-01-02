"""Each client apart, in the database and not only in the code."""

import psycopg
import pytest

from callprep import db

TABLES = ["call", "turn", "crm_row", "sync_state", "proof"]


def count(cur, table, client_id):
    return cur.execute(f"SELECT count(*) AS n FROM {table} WHERE client_id = %s", [client_id]).fetchone()["n"]


def test_as_one_client_the_other_ones_rows_give_zero():
    with db.for_client("dana") as cur:
        assert count(cur, "turn", "dana") > 0
        for table in TABLES:
            assert count(cur, table, "blake") == 0


def test_with_no_client_set_there_are_no_rows():
    with db.pool().connection() as conn:
        for table in TABLES:
            assert conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0


def test_two_requests_on_one_pooled_connection_leave_nothing_over():
    db.close()
    db.pool(size=1)
    with db.for_client("dana") as cur:
        first = cur.execute("SELECT pg_backend_pid() AS pid").fetchone()["pid"]
    with db.pool().connection() as conn:
        assert conn.execute("SELECT pg_backend_pid() AS pid").fetchone()["pid"] == first
        assert conn.execute("SELECT coalesce(current_setting('app.client_id', true), '') AS c").fetchone()["c"] == ""
        assert conn.execute("SELECT count(*) AS n FROM turn").fetchone()["n"] == 0
    db.close()


def test_a_proof_cannot_point_at_another_clients_turn():
    with pytest.raises(psycopg.errors.ForeignKeyViolation), db.for_client("dana") as cur:
        cur.execute(db.sql("add_proof"), ["dana", "blake-2026-12-11", 2, "x", "", ""])


def test_a_proof_cannot_be_written_for_another_client():
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.for_client("dana") as cur:
        cur.execute(db.sql("add_proof"), ["blake", "blake-2026-12-11", 2, "x", "", ""])


def test_the_app_role_owns_no_table_and_cannot_bypass_row_security():
    with db.pool().connection() as conn:
        role = conn.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user").fetchone()
        assert role == {"rolsuper": False, "rolbypassrls": False}
        owned = conn.execute("SELECT count(*) AS n FROM pg_tables WHERE tableowner = current_user").fetchone()
        assert owned["n"] == 0
        forced = conn.execute(
            "SELECT relname FROM pg_class WHERE relnamespace = 'callprep'::regnamespace AND relkind = 'r' "
            "AND relrowsecurity AND relforcerowsecurity"
        ).fetchall()
        assert {r["relname"] for r in forced} == set(TABLES)
