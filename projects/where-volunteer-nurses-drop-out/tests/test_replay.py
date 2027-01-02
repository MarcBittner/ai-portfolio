"""Ten nurses worked through by hand: dates in, ready date out, for each change.

Column order: day of application, then the day each step ended (interview invite, interview,
license check, references, free weeks), day given up, day last heard. "-" means never.
Results per change are the ready date "for sure" and the ready date "up to"; "-" is not ready.
Office middle values used for unfinished steps: license 30, references 20 (NL 0), free weeks 10.
Sailing day is 2026-11-16.
"""
from datetime import date

import pytest

from nursedrop import replay
from nursedrop.count import Record

MIDDLE = {"UK": [5, 10, 30, 20, 10], "NL": [5, 10, 30, 0, 10], "US": [5, 10, 30, 2, 10]}


def d(text):
    return None if text == "-" else date.fromisoformat("2026-" + text)


# name, office, applied, five ends, gave up, last heard, later-weeks, results
NURSES = [
    # 1 ready long ago: check-first moves her 14 days (05-01+30), one-form 20 days, weeks-first nothing.
    ("early", "UK", "05-01", ["05-05", "05-15", "06-14", "07-04", "07-14"], "-", "07-14", False,
     {"nothing": ("07-14", "07-14"), "check-first": ("06-30", "06-30"), "one-form": ("06-24", "06-24"),
      "weeks-first": ("07-04", "07-04")}),
    # 2 UK, missed the ship by 14 days: check 40 days, references 30, weeks 5.
    # check-first: 08-01+40=09-10, but interview 09-01 -> max; +30 = 10-01, +5 = 10-06.
    # one-form: references 09-01+30=10-01, check ends 10-11 -> 10-11, +5 = 10-16.
    ("missed", "UK", "08-01", ["08-08", "09-01", "10-11", "11-10", "11-15"], "-", "11-10", False,
     {"nothing": ("11-15", "11-15"), "check-first": ("10-16", "10-16"), "one-form": ("10-16", "10-16"),
      "weeks-first": ("11-10", "11-10")}),
    # 3 finished after the ship sailed. check-first: max(08-10+40=09-19, 09-20) +30 = 10-20, +5 = 10-25.
    ("late", "UK", "08-10", ["08-15", "09-20", "10-30", "11-29", "12-04"], "-", "11-01", False,
     {"nothing": ("-", "-"), "check-first": ("10-25", "10-25"), "one-form": ("11-04", "11-04"),
      "weeks-first": ("-", "-")}),
    # 4 waits for references, never finished: length unknown, so never "for sure".
    # check-first: check ends max(08-01+40, 08-20)=09-10, references 20 -> 09-30, weeks 10 -> 10-10.
    # one-form: references 08-20+20=09-09, check 09-29, weeks -> 10-09.
    ("open-ref", "UK", "08-01", ["08-08", "08-20", "09-29", "-", "-"], "-", "11-01", False,
     {"nothing": ("-", "-"), "check-first": ("-", "10-10"), "one-form": ("-", "10-09"), "weeks-first": ("-", "-")}),
    # 5 gave up at the license check on 09-30. check-first: check 30 from 08-01 = 08-31,
    # references 20 = 09-20, weeks 10 = 09-30: not before the day she gave up.
    ("gave-same-day", "UK", "08-01", ["08-05", "08-15", "-", "-", "-"], "09-30", "09-30", False,
     {"nothing": ("-", "-"), "check-first": ("-", "-"), "one-form": ("-", "-"), "weeks-first": ("-", "-")}),
    # 6 the same, one day later: now ready before it, but only "up to".
    ("gave-after", "UK", "08-01", ["08-05", "08-15", "-", "-", "-"], "10-01", "10-01", False,
     {"nothing": ("-", "-"), "check-first": ("-", "09-30"), "one-form": ("-", "-"), "weeks-first": ("-", "-")}),
    # 7 Dutch: one word for check and references (40 days). one-form moves nothing.
    # check-first: max(09-01+40=10-11, 09-15) = 10-11, weeks 5 = 10-16.
    ("dutch", "NL", "09-01", ["09-05", "09-15", "10-25", "10-25", "10-30"], "-", "10-30", False,
     {"nothing": ("10-30", "10-30"), "check-first": ("10-16", "10-16"), "one-form": ("10-30", "10-30"),
      "weeks-first": ("10-25", "10-25")}),
    # 8 told us her weeks are after the ship: asking earlier does not change the weeks.
    ("later", "US", "06-01", ["06-05", "06-15", "07-15", "07-17", "-"], "-", "11-01", True,
     {"nothing": ("-", "-"), "check-first": ("-", "-"), "one-form": ("-", "-"), "weeks-first": ("-", "-")}),
    # 9 still waits for the interview: no change moves that.
    ("no-interview", "US", "10-20", ["10-25", "-", "-", "-", "-"], "-", "11-01", False,
     {"nothing": ("-", "-"), "check-first": ("-", "-"), "one-form": ("-", "-"), "weeks-first": ("-", "-")}),
    # 10 silent since 09-01. check-first would have had her ready for sure only on a finished record:
    # her check is open, so "up to": 06-01+30=07-01 < interview 08-20 -> 08-20, +2, +10 = 09-01.
    ("silent", "US", "06-01", ["06-05", "08-20", "-", "-", "-"], "-", "09-01", False,
     {"nothing": ("-", "-"), "check-first": ("-", "09-01"), "one-form": ("-", "-"), "weeks-first": ("-", "-")}),
]


def record(office, applied, ends, gave, heard, later):
    return Record(app="x", contact="c", office=office, start=d(applied), ends=[d(e) for e in ends],
                  gave_up=d(gave), later=later, heard=d(heard))


@pytest.mark.parametrize("nurse", NURSES, ids=[n[0] for n in NURSES])
def test_by_hand(nurse):
    _, office, applied, ends, gave, heard, later, results = nurse
    r = record(office, applied, ends, gave, heard, later)
    for change, (sure, upto) in results.items():
        got = (replay.ready(r, change), replay.ready(r, change, MIDDLE[office]))
        assert got == (d(sure), d(upto)), change


def test_no_step_ends_before_it_began():
    for _, office, applied, ends, gave, heard, later, _results in NURSES:
        r = record(office, applied, ends, gave, heard, later)
        for change in replay.CHANGES:
            days = [r.start] + [m for m in replay.moved(r, change, MIDDLE[office]) if m]
            assert days == sorted(days)
