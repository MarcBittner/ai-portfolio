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
