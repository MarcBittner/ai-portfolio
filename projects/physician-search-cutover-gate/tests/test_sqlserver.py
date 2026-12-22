"""The procedure files on a real SQL Server. Needs MSSQL_PORT and MSSQL_PASSWORD (ci.sh sets them)."""

import os

import pytest

from cutover.data import COLUMNS, SAVED_SEARCHES, physicians
from cutover.gate import DRAFTS
from cutover.search import SQL_DIR, connect, params, procedure_text, run_new

pytestmark = pytest.mark.skipif(not os.environ.get("MSSQL_PORT"), reason="no SQL Server")
CALL = ("EXEC dbo.usp_PhysicianSearch @specialty=%(specialty)s, @state=%(state)s, "
        "@available_by=%(available_by)s, @sponsor_visa=%(sponsor_visa)s, @today=%(today)s")


@pytest.fixture(scope="module")
def cursor():
    import pymssql

    conn = pymssql.connect("127.0.0.1", "sa", os.environ["MSSQL_PASSWORD"], port=os.environ["MSSQL_PORT"],
                           autocommit=True)
    cur = conn.cursor()
    cur.execute("IF DB_ID('sourcing') IS NOT NULL DROP DATABASE sourcing")
    cur.execute("CREATE DATABASE sourcing")
    cur.execute("USE sourcing")
    cur.execute((SQL_DIR / "schema.sql").read_text())
    rows, licenses = physicians()
    cur.executemany(f"INSERT INTO physician VALUES ({','.join(['%s'] * len(COLUMNS))})", rows)
    cur.executemany("INSERT INTO state_license VALUES (%s, %s)", licenses)
    yield cur
    conn.close()


@pytest.mark.parametrize("draft", DRAFTS)
def test_procedure_returns_what_the_live_page_shows(cursor, draft):
    cursor.execute(procedure_text(draft))
    lite = connect()
    for search in [*SAVED_SEARCHES, {}]:
        cursor.execute(CALL, params(search))
        assert [r[0] for r in cursor.fetchall()] == [r["id"] for r in run_new(lite, draft, search)]


def test_sort_parameter_really_is_injectable(cursor):
    cursor.execute(procedure_text("draft3"))
    cursor.execute("EXEC dbo.usp_PhysicianSearch @today='2026-12-01', "
                   "@sort=N'p.id; SELECT COUNT(*) FROM physician WHERE opt_out_flag = ''Y'''")
    cursor.fetchall()
    assert cursor.nextset()
    assert cursor.fetchone()[0] > 0
