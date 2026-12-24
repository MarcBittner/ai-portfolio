"""Cases worked out by hand on a calendar before the code was written."""
from datetime import date

import pytest

from inforce.versions import NoticeError, Version, parse_notice, resolve

D = date


def v(source, start, *, issued=None, until=None, by="action", programs=("Vouchers", "Public housing"), text="t", section="4.1"):
    return Version(section=section, title="Term", source=source, issued=issued or start, start=start, until=until,
                   applies_by=by, programs=tuple(programs), text=text + source)


BASE = v("Handbook", D(2024, 1, 1))
TEMP = v("2026-02", D(2026, 3, 1), issued=D(2026, 2, 10), until=D(2026, 12, 31), programs=["Vouchers"])


@pytest.mark.parametrize("day, program, source", [
    (D(2026, 2, 28), "Vouchers", "Handbook"),       # the day before it starts
    (D(2026, 3, 1), "Vouchers", "2026-02"),         # first day counts
    (D(2026, 12, 31), "Vouchers", "2026-02"),       # last day counts
    (D(2027, 1, 1), "Vouchers", "Handbook"),        # expired, so the older text is back
    (D(2026, 6, 1), "Public housing", "Handbook"),  # the notice is for another program
])
def test_temporary_notice_starts_ends_and_reverts(day, program, source):
    r = resolve([BASE, TEMP], program, day, None)
    assert (r.outcome, r.version.source) == ("in force", source)


def test_same_action_day_two_families_two_rules():
    new = v("2026-04", D(2026, 7, 1), issued=D(2026, 5, 5), by="application")
    assert resolve([BASE, new], "Vouchers", D(2026, 9, 1), D(2026, 6, 30)).version.source == "Handbook"
    assert resolve([BASE, new], "Vouchers", D(2026, 9, 1), D(2026, 7, 1)).version.source == "2026-04"


def test_missing_application_date_is_asked_for_only_when_it_can_change_the_rule():
    new = v("2026-04", D(2026, 7, 1), by="application")
    assert resolve([BASE, new], "Vouchers", D(2026, 9, 1), None).outcome == "needs application date"
    # Nobody can apply after the action, so before July the answer is already known.
    assert resolve([BASE, new], "Vouchers", D(2026, 6, 30), None).version.source == "Handbook"
    other = v("2026-05", D(2026, 7, 1), by="application", programs=["Public housing"])
    assert resolve([BASE, other], "Vouchers", D(2026, 9, 1), None).version.source == "Handbook"


def test_rescinded_section_has_no_text_in_force():
    gone = v("2026-09", D(2026, 10, 1), text="")
    gone = Version(**{**gone.__dict__, "text": ""})
    assert resolve([BASE, gone], "Vouchers", D(2026, 9, 30), None).outcome == "in force"
    assert resolve([BASE, gone], "Vouchers", D(2026, 10, 1), None).outcome == "rescinded"


def test_two_notices_whose_order_is_unclear_go_to_a_person():
    # B was issued later but starts earlier. On 5 December both apply and neither clearly wins.
    a = v("A", D(2026, 12, 1), issued=D(2026, 2, 1))
    b = v("B", D(2026, 4, 1), issued=D(2026, 3, 1))
    assert resolve([BASE, a, b], "Vouchers", D(2026, 11, 30), None).version.source == "B"
    r = resolve([BASE, a, b], "Vouchers", D(2026, 12, 5), None)
    assert r.outcome == "conflict" and {x.source for x in r.rivals} == {"A", "B"}
    same_day = v("C", D(2026, 4, 1), issued=D(2026, 3, 1))
    assert resolve([BASE, b, same_day], "Vouchers", D(2026, 5, 1), None).outcome == "conflict"


def test_nothing_in_force_before_the_first_text():
    assert resolve([BASE], "Vouchers", D(2023, 12, 31), None).outcome == "none"


def test_each_version_says_why_it_does_or_does_not_apply():
    r = resolve([BASE, TEMP], "Vouchers", D(2027, 1, 15), None)
    assert [(x["source"], x["state"]) for x in r.trail] == [("2026-02", "Expired"), ("Handbook", "In force")]
    r = resolve([BASE, TEMP], "Vouchers", D(2026, 5, 1), None)
    assert [(x["source"], x["state"]) for x in r.trail] == [("2026-02", "In force"), ("Handbook", "Replaced")]


NOTICE = """NOTICE 2027-01
Issued: 2026-12-15

Amends section 3.4
Programs: all
Applies to: actions effective on or after 2027-01-01
Until: 2027-12-31
Text: The limit is $55,000.
It is reviewed each year.

Rescinds section 4.3
Programs: Vouchers, Public housing
Applies to: applications received on or after 2027-02-01

Adds section 8.1 Remote briefings
Programs: Vouchers
Applies to: actions effective on or after 2027-01-01
Text: A briefing may be held by video.
"""


def test_parse_notice():
    a, b, c = parse_notice(NOTICE, {"3.4": "Assets", "4.3": "Utilities"})
    assert (a.section, a.title, a.start, a.until, a.applies_by) == ("3.4", "Assets", D(2027, 1, 1), D(2027, 12, 31), "action")
    assert a.text == "The limit is $55,000. It is reviewed each year." and len(a.programs) == 3
    assert (b.text, b.applies_by, b.programs) == ("", "application", ("Vouchers", "Public housing"))
    assert (c.section, c.title) == ("8.1", "Remote briefings")


@pytest.mark.parametrize("change, message", [
    (("NOTICE 2027-01", "Memo"), "line 1"),
    (("Issued: 2026-12-15", "Issued: soon"), "line 2"),
    (("section 3.4", "section 9.9"), "9.9 is not in the library"),
    (("Programs: all", "Programs: Everyone"), "Everyone"),
    (("on or after 2027-01-01\nUntil", "sometime\nUntil"), "line 6"),
    (("Until: 2027-12-31", "Until: 2026-12-31"), "ends before it starts"),
    (("Text: The limit is $55,000.\nIt is reviewed each year.\n", ""), "no Text"),
    (("section 8.1 Remote briefings", "section 3.4 Remote briefings"), "already in the library"),
    (("2027-01-01\nUntil", "2027-02-30\nUntil"), "2027-02-30 is not a date"),
    (("Until: 2027-12-31\nText: The limit is $55,000.", "Text: The limit is $55,000.\nUntil: 2027-12-31"),
     "before the Text line"),
    (("Programs: all", "Programs: all\nPrograms: Vouchers"), "twice"),
])
def test_a_bad_notice_names_its_line(change, message):
    assert change[0] in NOTICE
    with pytest.raises(NoticeError) as e:
        parse_notice(NOTICE.replace(*change, 1), {"3.4": "Assets", "4.3": "Utilities"})
    assert message in str(e.value)
