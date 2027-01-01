import pytest

from helperpick import sqlrun


def test_a_read_works():
    out = sqlrun.run("SELECT ServiceName, round(sum(BilledCost), 2) FROM charges GROUP BY ServiceName ORDER BY 1")
    assert out["rows"] and len(out["columns"]) == 2
    assert sqlrun.run("WITH a AS (SELECT BilledCost AS b FROM charges) SELECT count(*) FROM a")["rows"][0][0] > 3000


@pytest.mark.parametrize("sql", [
    "DELETE FROM charges",
    "UPDATE charges SET BilledCost = 0",
    "DROP TABLE charges",
    "SELECT 1; SELECT 2",
    "SELECT * FROM charges; DELETE FROM charges",
    "SELECT * FROM secrets",
    "SELECT name FROM sqlite_master",
    "PRAGMA table_info(charges)",
    "SELECT * FROM pragma_table_info('charges')",
    "ATTACH DATABASE ':memory:' AS other",
    "SELECT load_extension('x')",
    "SELECT randomblob(1000000000)",
])
def test_everything_else_is_refused(sql):
    with pytest.raises(sqlrun.Refused):
        sqlrun.run(sql)


def test_rows_and_time_are_limited():
    with pytest.raises(sqlrun.Refused, match="rows"):
        sqlrun.run("SELECT * FROM charges")
    with pytest.raises(sqlrun.Refused, match="time"):
        sqlrun.run("SELECT count(*) FROM charges a, charges b, charges c")
