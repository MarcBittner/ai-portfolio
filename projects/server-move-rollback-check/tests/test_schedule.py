from datetime import datetime

import pytest

from movecheck.scan import Task
from movecheck.schedule import first_run


def task(next_run, kind, days="", months="", repeat="Disabled"):
    return Task("t", "", next_run, kind, days, months, repeat, None)


SUNDAY = datetime(2027, 1, 17, 0, 25)


@pytest.mark.parametrize("given, expected", [
    (task("12/31/2026 2:00:00 AM", "monthly", "31", "Every month"), datetime(2027, 1, 31, 2)),
    (task("11/30/2026 2:00:00 AM", "monthly", "30", "JAN, MAR"), datetime(2027, 1, 30, 2)),
    (task("12/16/2026 2:00:00 AM", "monthly", "16", "Every month"), datetime(2027, 2, 16, 2)),
    (task("12/16/2026 2:00:00 AM", "monthly", "16", "MAR"), datetime(2027, 3, 16, 2)),
    (task("12/29/2026 1:30:00 AM", "daily", "Every 1 day(s)"), datetime(2027, 1, 17, 1, 30)),
    (task("12/29/2026 1:30:00 AM", "daily", "Every 7 day(s)"), datetime(2027, 1, 19, 1, 30)),
    (task("1/3/2027 4:00:00 AM", "weekly", "SUN", "Every 1 week(s)"), datetime(2027, 1, 17, 4)),
    (task("1/4/2027 4:00:00 AM", "weekly", "MON, THU", "Every 1 week(s)"), datetime(2027, 1, 18, 4)),
    (task("2/20/2027 4:00:00 AM", "one time only"), datetime(2027, 2, 20, 4)),
    (task("1/2/2027 4:00:00 AM", "one time only"), None),
    (task("N/A", "at system start up"), None),
    (task("1/16/2027 11:50:00 PM", "one time only, minute", repeat="0 Hour(s), 30 Minute(s)"),
     datetime(2027, 1, 17, 0, 50)),
])
def test_first_run_after_the_decision(given, expected):
    assert first_run(given, SUNDAY, "mdy") == expected


def test_day_first_dates():
    assert first_run(task("03/02/2027 04:00:00", "one time only"), SUNDAY, "dmy") == datetime(2027, 2, 3, 4)
    assert first_run(task("31/01/2027 04:00:00", "one time only"), SUNDAY, "mdy") == datetime(2027, 1, 31, 4)


def test_last_day_of_a_short_month():
    assert first_run(task("1/31/2027 2:00:00 AM", "monthly", "31", "Every month"), datetime(2027, 2, 1), "mdy") == (
        datetime(2027, 3, 31, 2))
