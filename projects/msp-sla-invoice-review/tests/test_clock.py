"""Every expected number here was counted by hand from a calendar. November 2026 starts on a Sunday."""
from datetime import datetime

from slareview.contract import Contract


def at(cal, text):
    return datetime.fromisoformat(text).replace(tzinfo=cal.tz)


def test_only_support_hours_count(terms):
    cal = Contract(**terms).calendar()
    # Fri 6 Nov 16:00-18:00 is 120, the weekend is 0, Mon 9 Nov 08:00-09:30 is 90.
    assert cal.minutes(at(cal, "2026-11-06T16:00"), at(cal, "2026-11-09T09:30")) == 210


def test_holidays_do_not_count(terms):
    cal = Contract(**terms).calendar()
    # Wed 25 Nov 17:00-18:00 is 60, Thu and Fri are holidays, Mon 30 Nov 08:00-08:15 is 15.
    assert cal.minutes(at(cal, "2026-11-25T17:00"), at(cal, "2026-11-30T08:15")) == 75


def test_around_the_clock_counts_the_extra_hour_when_clocks_go_back(terms):
    cal = Contract(**terms).calendar()
    # Sat 31 Oct 23:00 to Sun 1 Nov 03:00 reads as four hours on the wall and is five.
    assert cal.minutes(at(cal, "2026-10-31T23:00"), at(cal, "2026-11-01T03:00"), always=True) == 300


def test_the_moment_a_target_runs_out(terms):
    cal = Contract(**terms).calendar()
    # 60 minutes are left on Friday, so minute 150 falls on Monday at 09:30.
    assert cal.advance(at(cal, "2026-11-06T17:00"), 150) == at(cal, "2026-11-09T09:30")
