"""Every expected date here was counted by hand on a 2026/2027 wall calendar."""
from datetime import date

import pytest

from docketupdate.counting import closed, count


def d(m, day, y=2027):
    return date(y, m, day)


@pytest.mark.parametrize(("start", "days", "direction", "mail", "expected"), [
    # 30 days before Mon Sep 20 is Sat Aug 21; a period before an event keeps going back: Fri Aug 20.
    (d(9, 20), 30, "before", False, d(8, 20)),
    # 14 days before Mon Sep 20 is Labor Day Sep 6; back over Sunday and Saturday: Fri Sep 3.
    (d(9, 20), 14, "before", False, d(9, 3)),
    (d(5, 17), 30, "before", False, d(4, 16)),
    # 30 days after Dec 18 is Sun Jan 17; Jan 18 is Martin Luther King Jr. Day; Tue Jan 19; 3 mail days: Fri Jan 22.
    (d(12, 18, 2026), 30, "after", True, d(1, 22)),
    (d(12, 18, 2026), 30, "after", False, d(1, 19)),
    # Mail days that end on a weekend roll again: Jan 6 + 21 = Wed Jan 27, + 3 = Sat Jan 30, Mon Feb 1.
    (d(1, 6), 21, "after", True, d(2, 1)),
    # Jul 4 is a Sunday, observed Monday Jul 5: Jun 14 + 21 = Jul 5, so Tue Jul 6.
    (d(6, 14), 21, "after", False, d(7, 6)),
    # Juneteenth is a Saturday. The Friday before is not a sure holiday, so it is never used to gain time.
    (d(6, 4), 14, "after", False, d(6, 18)),
    (d(7, 2), 14, "before", False, d(6, 17)),
    (d(1, 19), 30, "after", False, d(2, 18)),
])
def test_count(start, days, direction, mail, expected):
    assert count(start, days, direction, mail=mail).date == expected


def test_steps_say_why_the_date_was_moved():
    steps = " ".join(count(d(9, 20), 14, "before").steps)
    assert "Mon, Sep 6, 2027" in steps and "Labor Day" in steps and "Fri, Sep 3, 2027" in steps


def test_floating_holidays():
    assert closed(d(1, 18), "after") == "Martin Luther King Jr. Day"
    assert closed(d(2, 15), "after") == "Washington's Birthday"
    assert closed(d(5, 31), "after") == "Memorial Day"
    assert closed(d(11, 25), "after") == "Thanksgiving Day"
    assert closed(d(11, 26), "after") is None
