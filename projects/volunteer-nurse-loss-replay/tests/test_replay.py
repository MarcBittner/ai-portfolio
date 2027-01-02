"""The replay, against ten nurses worked through by hand.

Made-up middle values of one office: interview 14 days, license check 28, references 18, dates 6.
Ship sails November 16, 2026. "sure" needs every length from the history; "up to" may use the middle value.
"""

from datetime import date

import pytest
from nurses import d, nurse

from nurseloss.journey import read
from nurseloss.replay import CHANGES, replay

MEDIANS = {(office, step): days for office in ("us", "uk", "nl")
           for step, days in {"form": 1, "interview": 14, "license": 28, "references": 18, "dates": 6}.items()}

TEN = {
    # 1: ready in May, nothing can take that away.
    "one": nurse("one", created=d(3, 1), form=d(3, 2), interview=d(3, 16), license=d(4, 13), refs=d(5, 1),
                 ready=d(5, 7)),
    # 2: dates agreed November 18, two days late. Check 30 days, references 41, dates 8.
    "two": nurse("two", created=d(8, 10), form=d(8, 11), interview=d(8, 31), license=d(9, 30), refs=d(11, 10),
                 ready=d(11, 18)),
    # 3: a reference came back on the wrong form October 1; the right one November 12.
    "three": nurse("three", created=d(8, 1), form=d(8, 2), interview=d(8, 16), license=d(9, 15), sent_back=d(10, 1),
                   refs=d(11, 12), ready=d(11, 20)),
    # 4: gave up August 25, still waiting for the check.
    "four": nurse("four", created=d(6, 1), form=d(6, 2), interview=d(6, 16), withdrawn=d(8, 25)),
    # 5: gave up nine days after the interview.
    "five": nurse("five", created=d(6, 1), form=d(6, 2), interview=d(6, 16), withdrawn=d(6, 25)),
    # 6: waiting for an interview since October 20.
    "six": nurse("six", created=d(10, 19), form=d(10, 20)),
    # 7: gave up before dates were agreed.
    "seven": nurse("seven", created=d(7, 1), form=d(7, 2), interview=d(7, 16), license=d(8, 13), refs=d(8, 31),
                   withdrawn=d(9, 2)),
    # 8: the check came back after the day she gave up.
    "eight": nurse("eight", created=d(5, 4), form=d(5, 5), interview=d(5, 19), withdrawn=d(6, 1), license=d(6, 16)),
    # 9: complete on sailing day itself.
    "nine": nurse("nine", "nl", created=d(9, 1), form=d(9, 2), interview=d(9, 16), license=d(10, 14), ready=d(11, 16)),
    # 10: nothing heard since April 20.
    "ten": nurse("ten", created=d(3, 1), heard=d(4, 20), form=d(3, 2), interview=d(3, 16), license=d(4, 13)),
}

NO, UP, YES = (False, False), (False, True), (True, True)
#          nothing  early check  one form  weeks first
BY_HAND = {
    "one": (YES, YES, YES, YES),
    "two": (NO, YES, NO, YES),
    "three": (NO, YES, YES, YES),
    "four": (NO, UP, NO, UP),
    "five": (NO, NO, NO, NO),
    "six": (NO, NO, NO, NO),
    "seven": (NO, UP, NO, UP),
    "eight": (NO, NO, NO, NO),
    "nine": (YES, YES, YES, YES),
    "ten": (NO, NO, NO, NO),
}


@pytest.mark.parametrize("name", list(TEN))
def test_ten_nurses_by_hand(name):
    got = tuple(replay(read(TEN[name]), change, MEDIANS).counts for change in CHANGES)
    assert got == BY_HAND[name]


@pytest.mark.parametrize("name,change,ready", [
    ("two", "early_check", date(2026, 10, 29)),
    ("three", "one_form", date(2026, 10, 9)),
    ("three", "early_check", date(2026, 11, 6)),
    ("four", "early_check", date(2026, 7, 24)),
    ("seven", "weeks_first", date(2026, 8, 31)),
])
def test_ready_days_by_hand(name, change, ready):
    assert replay(read(TEN[name]), change, MEDIANS).ready == ready


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("name", list(TEN))
def test_no_step_ends_before_it_begins(name, change):
    assert all(end >= start for start, end in replay(read(TEN[name]), change, MEDIANS).spans.values())
