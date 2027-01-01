import pytest
import six

from morninghold import engine, trace
from morninghold.data import read_csv, two_nights, vendor_rename, write_csv

HELD_LAST_NIGHT = {"received", "late30", "late_share", "calls"}


def desk(monday=None, tonight=None):
    if monday is None:
        monday, agreed = two_nights()
        tonight = vendor_rename(agreed)
    d = engine.Desk(monday, tonight)
    d.check()
    return d


@pytest.mark.parametrize("key", list(six.BY_HAND))
def test_each_number_against_the_sum_done_by_hand(key):
    assert engine.values(six.files()[1])[key] == six.BY_HAND[key]


def test_agreed_files_hold_nothing():
    for seed in range(6):
        monday, tonight = two_nights(seed)
        assert engine.evaluate(monday, tonight).held == {}
        assert engine.evaluate(monday, monday).held.keys() <= set(engine.NUMBERS)


def test_the_count_of_late_loans_is_held_though_it_shows_no_amount():
    monday, agreed = two_nights()
    result = engine.evaluate(monday, vendor_rename(agreed))
    assert set(result.held) == HELD_LAST_NIGHT
    assert ("payments", "amount") in engine.depends("late30")
    assert "amount" not in engine.NUMBERS["late30"].sql


def test_a_harmless_new_column_holds_nothing():
    monday, tonight = two_nights()
    header, rows = read_csv(tonight["payments"])
    extra = write_csv([*header, "channel"], [{**r, "channel": "web"} for r in rows])
    assert engine.evaluate(monday, {**tonight, "payments": extra}).held == {}


def test_held_numbers_show_monday_and_are_never_mixed():
    monday, agreed = two_nights()
    d = desk()
    old, new = engine.values(monday), engine.values(agreed)
    for key, row in d.published().items():
        assert (row["night"], row["value"]) == (("Monday", old[key]) if key in HELD_LAST_NIGHT
                                                else ("Tuesday", new[key]))


def test_the_sentence_agrees_with_the_cards():
    d = desk()
    assert d.sentence() == ("8 of 12 numbers are good from last night. 4 are held and still show Monday's.")
    assert sum(r["night"] == "Tuesday" for r in d.published().values()) == 8
    d.repair("without_fee")
    assert d.sentence() == "All 12 numbers are good from last night."
    assert all(r["night"] == "Tuesday" for r in d.published().values())


def test_the_first_reading_is_refused_and_changes_nothing():
    d = desk()
    before = d.snapshot()
    out = d.repair("same")
    assert out["outcome"] == "refused"
    assert out["short"] == 124_000
    assert out["wrongly_called"] == 31
    assert d.snapshot() == before


def test_the_second_reading_adds_up_and_is_loaded():
    d = desk()
    assert d.repair("without_fee")["outcome"] == "loaded"
    assert len(d.log()) == 1


def test_the_third_reading_is_refused():
    d = desk()
    before = d.snapshot()
    assert d.repair("without_interest")["outcome"] == "refused"
    assert d.snapshot() == before


def test_the_yes_pressed_twice_changes_nothing():
    d = desk()
    d.repair("without_fee")
    once, log = d.snapshot(), d.log()
    assert d.repair("without_fee")["outcome"] == "already"
    assert d.repair("same")["outcome"] == "already"
    assert (d.snapshot(), d.log()) == (once, log)


def test_a_refused_reading_pressed_twice_is_logged_once():
    d = desk()
    d.repair("same")
    d.repair("same")
    assert len(d.log()) == 1


def test_a_night_without_late_fees_cannot_tell_two_readings_apart():
    monday, agreed = two_nights(fee_payers=0)
    d = desk(monday, vendor_rename(agreed))
    before = d.snapshot()
    for reading in ("same", "without_fee"):
        out = d.repair(reading)
        assert out["outcome"] == "ambiguous"
        assert "Ask the vendor" in out["message"]
    assert d.snapshot() == before


def test_a_failure_while_loading_leaves_nothing_behind(monkeypatch):
    d = desk()
    before = d.snapshot()

    def boom(*_):
        raise RuntimeError("disk")

    monkeypatch.setattr(d, "_publish", boom)
    with pytest.raises(RuntimeError):
        d.repair("without_fee")
    assert (d.snapshot(), d.log()) == (before, [])


@pytest.mark.parametrize("join", ["a JOIN b USING (x)", "a NATURAL JOIN b"])
def test_a_join_without_on_is_refused(join):
    with pytest.raises(ValueError, match="ON"):
        trace.reads({"a": ["x"], "b": ["x"]}, f"SELECT count(*) FROM {join}")


def test_the_database_reports_a_column_used_only_in_a_condition():
    assert ("a", "y") in trace.reads({"a": ["x", "y"]}, "SELECT x FROM a WHERE y > 0")
    assert ("a", "") in trace.reads({"a": ["x"]}, "SELECT count(*) FROM a")


def test_money_is_never_floating_point():
    monday, tonight = two_nights()
    assert all(type(v) is int for v in engine.values(tonight).values())


def test_the_count_keeps_the_two_faults_apart():
    from morninghold import count

    result = count.run()
    assert result["changes"] == 20
    for way in ("ours", "usual"):
        assert result[way]["wrong_let_through"] <= result["wrong_numbers"]
        assert result[way]["held_for_nothing"] <= result["good_numbers"]
    assert result["wrong_numbers"] + result["good_numbers"] == 240
