"""Worked examples of the committee that wrote the counting rule (Rule 6, notes of 2005, 2009 and 2016)."""

from datetime import date

from duedates.counter import count

LABOR_2007 = {date(2007, 9, 3)}
PATRIOTS_2008 = {date(2008, 4, 21)}


def test_thirtieth_day_on_a_saturday_moves_past_the_holiday_monday():
    assert count(date(2007, 8, 2), 30, "forward", LABOR_2007).result == date(2007, 9, 4)


def test_counted_backward_the_same_saturday_goes_back_to_friday():
    assert count(date(2007, 9, 22), 21, "backward", LABOR_2007).result == date(2007, 8, 31)


def test_state_holiday_counts_forward_only():
    assert count(date(2008, 3, 22), 30, "forward", set(), PATRIOTS_2008).result == date(2008, 4, 22)
    assert count(date(2008, 5, 12), 21, "backward", set(), PATRIOTS_2008).result == date(2008, 4, 21)


def test_three_more_days_are_added_after_the_end_has_moved():
    got = count(date(2007, 8, 2), 30, "forward", LABOR_2007, three_more=True)
    assert (got.end_of_count, got.rolled, got.result) == (date(2007, 9, 1), date(2007, 9, 4), date(2007, 9, 7))


def test_the_end_is_looked_at_again_after_the_three_days():
    # Thursday Feb 11 plus three is Sunday the 14th, then the holiday Monday.
    got = count(date(2027, 1, 12), 30, "forward", {date(2027, 2, 15)}, three_more=True)
    assert got.result == date(2027, 2, 16)


def test_the_holiday_list_agrees_with_the_one_worked_out_from_the_statute():
    import json
    from pathlib import Path

    from second_counter import STATE, holidays

    data = json.loads((Path(__file__).parents[1] / "src/duedates/data/holidays.json").read_text())
    assert {date.fromisoformat(d) for d in data["federal"]} == {d for d in holidays(2027) if d.year == 2027}
    assert {date.fromisoformat(d) for d in data["state"]["MA"]} == STATE["MA"]


def test_both_counters_agree_on_every_start_day_of_2027():
    from datetime import timedelta

    from second_counter import holidays, walk

    federal = holidays(2027)
    state = {date(2027, 4, 19)}
    for offset in range(0, 240):
        start = date(2027, 1, 4) + timedelta(days=offset)
        for days, mail in ((14, False), (30, False), (30, True), (45, True)):
            want = walk(start, days, True, mail, "MA")
            assert count(start, days, "forward", federal, state, three_more=mail).result == want, (start, days, mail)
        later = start + timedelta(days=100)
        assert count(later, 90, "backward", federal, state).result == walk(later, 90, False, court="MA")
