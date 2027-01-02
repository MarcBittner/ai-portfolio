"""Closed means read back."""
from whoknows import closing


def row(office, system):
    return next(r for r in office.rows("p01") if r["system"] == system)


def test_closed_only_after_the_second_read():
    office = closing.Office()
    assert row(office, "Google Workspace")["word"] == "STILL OPEN"
    office.offboard("p01")
    r = row(office, "Google Workspace")
    assert r["word"] == "closed" and "5:15 PM" in r["detail"]


def test_a_change_that_does_not_stick_is_not_closed():
    office = closing.Office()
    office.ignore.add("Slack")
    office.offboard("p01")
    assert row(office, "Slack")["word"] == "STILL OPEN"


def test_old_aws_report_proves_nothing():
    office = closing.Office()
    office.offboard("p01")
    r = row(office, "AWS")
    assert r["word"] == "waiting" and "waiting for the next report, 9:10 PM" in r["detail"]


def test_new_aws_report_closes_and_an_active_key_alone_does_not():
    office = closing.Office()
    office.offboard("p01")
    office.new_aws_report("2026-12-18T21:10:00")
    assert row(office, "AWS")["word"] == "closed"
    office.aws["sofia"]["access_key_1_active"] = True
    office.new_aws_report("2026-12-19T01:10:00")
    assert row(office, "AWS")["word"] == "STILL OPEN"


def test_pressed_twice_sends_nothing_twice():
    office = closing.Office()
    office.offboard("p01")
    sent = list(office.sent)
    office.offboard("p01")
    assert office.sent == sent and len(sent) == len(set(sent))


def test_exactly_one_thing_is_still_open_for_sofia_and_it_is_first():
    office = closing.Office()
    office.offboard("p01")
    rows = office.rows("p01")
    assert [r["system"] for r in rows if r["word"] == "STILL OPEN"] == ["Shared login: Fax portal"]
    assert rows[0]["word"] == "STILL OPEN"
    laptop = next(r for r in rows if r["system"].startswith("Laptop"))
    assert laptop["word"] == "waiting" and "label sent" in laptop["detail"]
