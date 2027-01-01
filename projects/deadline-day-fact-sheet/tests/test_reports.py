from factsheet import check
from factsheet.sheet import make_sheet, report, waiting_sentence


def reports(store, reader):
    return {r["name"]: r["state"] for r in make_sheet(store, reader)["reports"]}


def test_lineup_follows_from_its_inputs(store):
    assert "lineup" not in reports(store, "scout")
    assert reports(store, "coach")["lineup"] == reports(store, "doctor")["lineup"] == "ready"


def test_the_late_file_holds_two_reports_and_releases_exactly_those(store):
    before = reports(store, "coach")
    held = sorted(k for k, v in before.items() if v == "waits")
    assert held == ["fit", "load"]
    check.deliver_camera_file(store)
    after = reports(store, "coach")
    assert sorted(k for k in before if before[k] != after[k]) == held
    assert make_sheet(store, "coach")["rows"][4]["value"] is not None


def test_guessed_address_looks_like_a_report_that_does_not_exist(store):
    assert report(store, "scout", "lineup") is None
    assert report(store, "scout", "no-such-report") is None
    assert report(store, "coach", "lineup")["title"]


def test_waiting_sentence_is_computed_from_the_arrivals():
    usual = ["13:30"] * 27 + ["15:00"] * 3
    slow = ["14:50"] * 30
    a = waiting_sentence(usual, deadline="15:00", rebuild=15, read=5, held=2)
    assert a.startswith("In 27 of 30 evenings this file was in by 1:30 PM.") and "At 2:40 PM the 2 reports" in a
    b = waiting_sentence(slow, deadline="15:00", rebuild=15, read=5, held=2)
    assert b != a and "2:50 PM" in b
