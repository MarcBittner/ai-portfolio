from pathlib import Path

import pytest
from helpers import files

from bankbooks import engine, generate

DATA = Path(generate.__file__).parent / "data"


def test_the_committed_files_are_what_the_generator_writes(tmp_path):
    generate.write(tmp_path)
    for path in sorted(DATA.rglob("*.csv")):
        assert (tmp_path / path.relative_to(DATA)).read_bytes() == path.read_bytes(), path


def test_sqlite_rolls_an_impossible_date_over():
    # The reason a date counts only when it comes back unchanged.
    import sqlite3

    assert sqlite3.connect(":memory:").execute("SELECT date('2026-02-31')").fetchone()[0] == "2026-03-03"


def test_last_nights_run_stops_and_tells_both_counts():
    result = engine.run("2026-12", repaired=False, rule=2)
    assert result["status"] == "stopped"
    check = result["check"]
    rows = (DATA / "2026-12" / "bank.csv").read_text().splitlines()[1:]
    days = [int(row.split(",")[1][:2]) for row in rows if row.startswith("LINE")]
    assert check["no_date"] == sum(d > 12 for d in days)
    assert check["other_month"] == sum(d < 12 for d in days)
    assert len(check["examples"]) == 3
    assert check["max_first"] == 31 and check["reading"] == "day_first"
    assert "lines" not in result and "pairs" not in result


def test_a_file_with_no_number_above_12_asks_a_person():
    bank, books = files([(5, None, -100), (7, None, -200)], [], order="DMY")
    bank = bank.replace("31/12/2026", "12/12/2026")
    result = engine.execute(bank, books, [("main", "MDY", "2000-01-01")], 2, "2026-12")
    assert result["status"] == "stopped" and result["check"]["reading"] == "ask"


@pytest.mark.parametrize("bad", ["31/11/2026", "2026-12-05", ""])
def test_a_date_that_does_not_exist_stops_the_run(bad):
    bank, books = files([(5, None, -100)], [])
    bank = bank.replace("LINE,12/05/2026", f"LINE,{bad}")  if bad else bank.replace("LINE,12/05/2026", "LINE,")
    assert engine.execute(bank, books, [("main", "MDY", "2000-01-01")], 2, "2026-12")["status"] == "stopped"


def test_a_balance_that_does_not_add_up_stops_the_run():
    bank, books = files([(5, None, -100)], [])
    bank = bank.replace(",,-1.00", ",,-2.00")
    result = engine.execute(bank, books, [("main", "MDY", "2000-01-01")], 2, "2026-12")
    assert result["status"] == "stopped" and result["check"]["balance_gap"] != 0


def test_the_repair_leaves_november_byte_for_byte():
    before = engine.run("2026-11", repaired=False, rule=2)
    after = engine.run("2026-11", repaired=True, rule=2)
    assert before["status"] == "done"
    assert before["result_file"].encode() == after["result_file"].encode()


def test_the_second_account_goes_through_the_same_step_untouched():
    text = (DATA / "savings-2026-12.csv").read_text()
    for repaired in (False, True):
        check = engine.check_file(text, "savings", engine.settings(repaired), "2026-12")
        assert check["passed"] and check["lines"] == 4
