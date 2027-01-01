import sqlite3

import pytest

from factsheet import check
from factsheet.sheet import make_sheet, to_bytes


@pytest.mark.parametrize("reader", ["scout", "coach"])
def test_planted_join_to_the_medical_table_is_refused(store, reader):
    planted = "SELECT s.value, m.note FROM claim_shared s LEFT JOIN claim_medical m ON m.player = s.player"
    with store.reader(reader) as con, pytest.raises(sqlite3.DatabaseError, match="prohibited|not authorized"):
        con.execute(planted).fetchall()


def test_counting_rows_of_the_medical_table_is_refused_too(store):
    with store.reader("scout") as con, pytest.raises(sqlite3.DatabaseError):
        con.execute("SELECT count(*) FROM claim_medical").fetchall()


@pytest.mark.parametrize("table", ["raw_medical", "raw_limit", "claim_limit", "sqlite_master"])
def test_scout_connection_reads_no_other_table(store, table):
    with store.reader("scout") as con, pytest.raises(sqlite3.DatabaseError):
        con.execute(f"SELECT * FROM {table}").fetchall()


def test_reader_connection_cannot_write(store):
    with store.reader("doctor") as con, pytest.raises(sqlite3.DatabaseError):
        con.execute("DELETE FROM claim_shared")


def test_200_medical_records_change_nothing_for_scout_and_coach(tmp_path):
    result = check.two_hundred(tmp_path)
    assert result["records"] == 200
    assert result["changed"]["scout"] == 0
    assert result["changed"]["coach"] == 0
    # The records are not inert: they do reach the reader who may see them.
    assert result["changed"]["doctor"] > 150


def test_positive_control_the_usual_way_leaks(tmp_path):
    result = check.two_hundred(tmp_path)
    assert result["usual_changed_scout"] > 0


def test_only_the_released_limit_moves_the_coach_sheet(store):
    before = make_sheet(store, "coach")
    scout_before = to_bytes(make_sheet(store, "scout"))
    store.write("UPDATE claim_limit SET minutes = 18")
    after = make_sheet(store, "coach")
    moved = [a["id"] for a, b in zip(before["rows"], after["rows"]) if a != b]
    assert moved == ["status"]
    assert to_bytes(make_sheet(store, "scout")) == scout_before


def test_the_counter_can_say_something_else(tmp_path):
    """Fed a maker that reads the medical table for the scout, the count is not 0."""
    def leaky(store, reader):
        sheet = make_sheet(store, reader)
        with store.reader("doctor") as con:
            sheet["stamp"] = con.execute("SELECT max(entered) FROM claim_medical").fetchone()[0]
        return sheet

    assert check.two_hundred(tmp_path, maker=leaky)["changed"]["scout"] > 100
