"""Each step alone, against answers worked out on a 2027 calendar."""
from datetime import date

import pytest

from taskerbench import dates, reader, steps
from taskerbench.sample import SAMPLE

S = SAMPLE["build"]["settings"]
OFFICES = SAMPLE["build"]["offices"]
MEMO_DAY = date(2027, 1, 4)


def read(memo, **settings):
    return reader.read(memo, {**S, **{f"read.{k}": v for k, v in settings.items()}})


def test_federal_holidays_move_to_the_nearest_weekday():
    days = dates.holidays(2027)
    assert {date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 5, 31), date(2027, 6, 18),
            date(2027, 7, 5), date(2027, 9, 6), date(2027, 10, 11), date(2027, 11, 11), date(2027, 11, 25),
            date(2027, 12, 24), date(2027, 12, 31)} == days


@pytest.mark.parametrize("start,n,end", [
    (date(2027, 1, 4), 8, date(2027, 1, 14)),
    (date(2027, 1, 4), 10, date(2027, 1, 19)),   # crosses the 18 January holiday
    (date(2027, 1, 21), -3, date(2027, 1, 15)),  # 20, 19, then over the holiday weekend
    (date(2026, 12, 30), 2, date(2027, 1, 4)),   # New Year's Day and a weekend
    (date(2027, 1, 4), 0, date(2027, 1, 4)),
])
def test_working_days(start, n, end):
    assert dates.add_working(start, n) == end


@pytest.mark.parametrize("text,due", [
    ("29 January 2027", date(2027, 1, 29)),
    ("29 Jan 27", date(2027, 1, 29)),
    ("January 29, 2027", date(2027, 1, 29)),
    ("2027-01-29", date(2027, 1, 29)),
    ("1/29/2027", date(2027, 1, 29)),
    ("29 Jan", date(2027, 1, 29)),
    ("2 Jan", date(2028, 1, 2)),                 # no year: the next one after the memo
    ("230300Z JAN 27", date(2027, 1, 22)),       # 21:00 the evening before, Central time
    ("150300Z JUL 27", date(2027, 7, 14)),       # 22:00 in summer time
    ("150530Z JUL 27", date(2027, 7, 15)),       # 00:30 in summer time
    ("ten (10) working days", date(2027, 1, 19)),
    ("10 calendar days", date(2027, 1, 14)),
    ("10 days", date(2027, 1, 14)),
    ("31 February 2027", None),
    ("whenever you can", None),
    (None, None),
])
def test_due_date(text, due):
    assert dates.resolve(text, MEMO_DAY, "working", "local") == due


def test_the_two_date_settings_change_the_answer():
    assert dates.resolve("10 working days", MEMO_DAY, "calendar", "local") == date(2027, 1, 14)
    assert dates.resolve("230300Z JAN 27", MEMO_DAY, "working", "as_written") == date(2027, 1, 23)


AMENDED = "Suspense: 29 January 2027.\n2. The suspense is changed from 29 January 2027 to 21 January 2027.\n" \
          "3. The board meets on 4 February 2027."


@pytest.mark.parametrize("rule,found", [
    ("first", "29 January 2027"), ("last", "4 February 2027"), ("amended", "21 January 2027")])
def test_three_ways_to_pick_the_suspense(rule, found):
    assert read(AMENDED, suspense=rule)["suspense"] == found


@pytest.mark.parametrize("memo,found", [
    ("This memo supersedes our memo of 2 December 2026. Suspense: 27 January 2027.", "27 January 2027"),
    ("Suspense: 27 January 2027. The suspense will not be extended to 3 February 2027.", "27 January 2027"),
    ("Reply no later than 27 January\n2027 to this office.", "27 January 2027"),
    ("Date: 4 January 2027\nPlease respond soon.", None),
    ("Paragraph 2 may be due for review.", None),
])
def test_amended_rule_is_not_fooled(memo, found):
    assert read(memo, suspense="amended")["suspense"] == found


def test_offices_and_marking():
    memo = "From: Travel Pay Office\nThe Supply Plans Division is the lead office. Coordinate with " \
           "Budget Execution Branch and Network Services Branch.\n(CUI) Names attached.\nThank you."
    got = read(memo)
    assert (got["lead"], got["coords"], got["marking"]) == (
        "Supply Plans Division", ["Budget Execution Branch", "Network Services Branch"], "CUI")
    assert read(memo, lead="first")["lead"] == "Travel Pay Office"
    assert read(memo, marking="banner")["marking"] == "UNCLASSIFIED"
    assert read("This memo holds no CUI.")["marking"] == "UNCLASSIFIED"


def test_missing_suspense_is_none_or_a_guess_as_the_prompt_says():
    assert read("Send comments.")["suspense"] is None
    assert read("Send comments.", missing="estimate")["suspense"] == "10 working days"


def test_plan_serial_and_parallel():
    due, coords = {"due": "2027-01-28"}, {"lead": "FE-2", "coords": ["FM-4", "IT-5"]}
    assert steps.plan(due, coords, S) == {"internal": "2027-01-21"}
    assert steps.plan(due, coords, {**S, "plan.review": "parallel"}) == {"internal": "2027-01-25"}


def test_gate_gives_every_reason():
    got = steps.gate({"marking": "CUI"}, {"due": None}, {"lead": "PA-1", "coords": ["?"]}, {"internal": None},
                     MEMO_DAY, S, OFFICES)
    assert got == {"decision": "hold", "reasons": ["no_date", "no_office", "cui"]}
