"""Nine traps, each answer worked out by hand from the made-up files before the checker existed."""

from datetime import UTC, datetime

import pytest

from reportforecast import engine


@pytest.fixture(scope="module")
def estate():
    return engine.load()


def one(estate, choice, job, local):
    found = [d for d in engine.work_out(estate, choice) if d.job == job and d.local == local]
    assert len(found) == 1, f"{job} {local}: {len(found)} deliveries"
    return found[0]


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_1_old_certificate_ends_at_759_pm_new_york(estate):
    assert one(estate, "none", "order-summary", "2027-03-19 18:00").state == "arrives"
    assert one(estate, "none", "inventory-count", "2027-03-19 20:15").state == "fails"


def test_2_a_time_the_clocks_skip_does_not_run(estate):
    east = one(estate, "none", "batch-register-east", "2027-03-14 02:30")
    assert east.state == "skipped" and east.attempts == ()
    west = one(estate, "none", "batch-register-west", "2027-03-14 02:30")
    assert west.state == "arrives" and west.attempts == (utc("2027-03-14 09:30"),)
    assert one(estate, "none", "inventory-count", "2027-03-12 20:15").attempts == (utc("2027-03-13 01:15"),)
    assert one(estate, "none", "inventory-count", "2027-03-15 20:15").attempts == (utc("2027-03-16 00:15"),)


def test_3_the_partners_own_certificate_ends(estate):
    assert one(estate, "partner", "supply-forecast", "2027-03-19 21:30").state == "arrives"
    late = one(estate, "partner", "supply-forecast", "2027-03-26 21:30")
    assert late.state == "fails" and "Partner Elm's certificate" in late.reason


def test_4_the_new_one_is_in_the_account_but_not_attached(estate):
    run = one(estate, "partner", "batch-register-west", "2027-03-28 02:30")
    assert run.state == "fails" and "not attached" in run.reason


def test_5_ends_in_nine_days_and_stops_nothing(estate):
    assert not [d for d in engine.work_out(estate, "none") if d.job == "quarterly-quality"]
    juniper = [c for c in engine.ending_but_harmless(estate) if c["partner"] == "juniper"]
    assert juniper[0]["ends"] == "2027-03-17" and juniper[0]["next_use"] == "2027-04-12"


def test_6_inactive_date_set_by_hand_wins(estate):
    assert one(estate, "partner", "cycle-count", "2027-03-23 20:45").state == "arrives"
    assert one(estate, "partner", "cycle-count", "2027-03-30 20:45").state == "fails"


def test_7_a_partner_that_holds_only_one(estate):
    assert one(estate, "none", "stock-movement", "2027-03-16 07:00").state == "arrives"
    assert one(estate, "none", "stock-movement", "2027-03-16 19:00").state == "fails"
    assert one(estate, "tonight", "stock-movement", "2027-03-15 19:00").state == "fails"
    assert one(estate, "tonight", "stock-movement", "2027-03-16 19:00").state == "arrives"
    assert one(estate, "thursday", "stock-movement", "2027-03-17 19:00").state == "fails"
    assert one(estate, "partner", "stock-movement", "2027-03-16 07:00").state == "arrives"
    assert one(estate, "partner", "stock-movement", "2027-03-16 19:00").state == "arrives"


def test_8_no_answer_is_not_known(estate):
    assert one(estate, "none", "supply-order", "2027-03-13 18:30").state == "arrives"
    assert one(estate, "none", "supply-order", "2027-03-20 18:30").state == "fails"
    assert one(estate, "tonight", "supply-order", "2027-03-13 18:30").state == "unknown"
    assert one(estate, "thursday", "supply-order", "2027-03-20 18:30").state == "unknown"
    linden = [d.state for d in engine.work_out(estate, "partner") if d.partner == "linden"]
    assert linden.count("unknown") == 4 and linden.count("fails") == 0


def test_9_a_retry_after_midnight_changes_nothing_and_counts_once(estate):
    run = one(estate, "none", "temperature-log", "2027-03-19 23:50")
    assert run.state == "fails" and len(run.attempts) == 2


def test_partner_by_partner_leaves_exactly_two_for_birch(estate):
    birch = [d.local for d in engine.work_out(estate, "partner") if d.partner == "birch" and d.state == "fails"]
    assert birch == ["2027-03-19 20:15", "2027-03-22 20:15"]


def test_way_back_is_worked_out(estate):
    # Friday, March 19, 7:59 PM in New York is 23:59:59 UTC, when the old certificate ends.
    assert engine.way_back(estate, "birch", engine.local("2027-03-08 17:00")) == utc("2027-03-19 23:59:59")
    # Cedar holds one: going back works only until it loads the new one, and never after that.
    assert engine.way_back(estate, "cedar", engine.local("2027-03-08 17:00")) == engine.local("2027-03-16 09:00")
    assert engine.way_back(estate, "cedar", engine.local("2027-03-18 17:00")) is None
    # Birch is switched after the old one ended.
    assert engine.way_back(estate, "birch", engine.local("2027-03-23 09:00")) is None


def test_partner_by_partner_has_one_change_a_day(estate):
    assert [(s["date"], s["partners"]) for s in engine.steps(estate, "partner")] == [
        ("2027-03-08", ["alder", "dogwood", "elm", "juniper"]),
        ("2027-03-11", ["fir"]),
        ("2027-03-12", ["hazel"]),
        ("2027-03-16", ["cedar"]),
        ("2027-03-18", ["linden"]),
        ("2027-03-23", ["birch"]),
    ]
