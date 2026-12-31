import sqlite3

import pytest

from restoreproof import checks

NOW = "2026-03-10T12:00:00+00:00"


def source(rows=50, newest="2026-03-10T02:00:00+00:00"):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE invoices (id INTEGER PRIMARY KEY, amount INTEGER, recorded_at TEXT)")
    for i in range(1, rows):
        con.execute("INSERT INTO invoices VALUES (?, ?, ?)", (i, i * 7, "2026-03-01T00:00:00+00:00"))
    con.execute("INSERT INTO invoices VALUES (?, ?, ?)", (rows, 1, newest))
    con.commit()
    return con


def run(dump, written, promise=24):
    return checks.check_backup(dump, written, promise_hours=promise, now=NOW)


def status(result):
    return {s["key"]: s["status"] for s in result["steps"]}


def test_a_good_backup_is_proven():
    con = source()
    result = run(checks.dump(con), checks.numbers(con))
    assert result["proven"] and result["readable"]
    assert set(status(result).values()) == {"passed"}
    assert result["age_hours"] == 10
    assert result["rows"] == 50
    assert result["seconds"] > 0


def test_a_cut_off_dump_does_not_open_and_nothing_else_is_claimed():
    con = source()
    text = checks.dump(con)
    result = run(text[: int(len(text) * 0.6)], checks.numbers(con))
    assert not result["proven"] and not result["readable"]
    assert status(result) == {
        "opens": "failed", "tables": "not run", "counts": "not run",
        "checksum": "not run", "fresh": "not run",
    }


def test_a_dump_cut_between_two_statements_is_still_cut_off():
    con = source()
    text = checks.dump(con)
    assert text.rstrip().endswith("COMMIT;")
    result = run(text.rstrip().removesuffix("COMMIT;"), checks.numbers(con))
    assert status(result)["opens"] == "failed"


def test_rows_missing_compared_with_the_numbers_written_at_backup_time():
    written = checks.numbers(source(rows=50))
    stale = source(rows=40, newest="2026-03-03T02:00:00+00:00")
    result = run(checks.dump(stale), written)
    assert not result["proven"]
    assert status(result) == {
        "opens": "passed", "tables": "passed", "counts": "failed",
        "checksum": "failed", "fresh": "failed",
    }
    assert "10" in next(s["detail"] for s in result["steps"] if s["key"] == "counts")


def test_changed_value_with_the_same_row_count_fails_the_checksum():
    con = source()
    written = checks.numbers(con)
    con.execute("UPDATE invoices SET amount = amount + 1 WHERE id = 3")
    con.commit()
    got = status(run(checks.dump(con), written))
    assert got["counts"] == "passed" and got["checksum"] == "failed"


def test_missing_table():
    con = source()
    written = checks.numbers(con)
    con.execute("CREATE TABLE other (id INTEGER PRIMARY KEY, recorded_at TEXT)")
    written["other"] = checks.numbers(con)["other"]
    con.execute("DROP TABLE other")
    got = status(run(checks.dump(con), written))
    assert got["tables"] == "failed"


@pytest.mark.parametrize("promise,expected", [(10, "passed"), (9, "failed")])
def test_promise_is_about_the_newest_record(promise, expected):
    con = source()
    result = run(checks.dump(con), checks.numbers(con), promise=promise)
    assert status(result)["fresh"] == expected
    assert result["readable"]
