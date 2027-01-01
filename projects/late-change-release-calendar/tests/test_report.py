from dataclasses import replace
from io import BytesIO

import pytest
from conftest import calendar, day, release
from openpyxl import load_workbook

from relcal.excel import workbook
from relcal.report import overview, report


def row(data, key):
    return next(r for r in data["rows"] if r["key"] == key)


def test_the_sentence_on_top_for_two_weeks(sample):
    assert report(sample, 2)["headline"] == (
        "Two releases move, four stay; no contract date is missed; one may not go live yet, "
        "because it has no way back that fits its night.")


def test_on_time_nothing_moves_and_no_message_is_needed(sample):
    data = report(sample, 0)
    assert data["headline"].startswith("Nothing moves; all six keep their dates")
    assert all(r["message"] is None and r["no_message"].startswith("No message needed") for r in data["rows"])


def test_four_weeks_names_the_missed_date_and_leaves_the_decision_to_a_person(sample):
    text = report(sample, 4)["headline"]
    assert "No calendar keeps every contract date" in text and "Eligibility 8.0" in text and "6 days" in text
    assert "a person" in text


def test_a_way_back_that_does_not_fit_is_a_no_go_with_the_sum(sample):
    claims = row(report(sample, 2), "CLM-72")
    assert claims["state"] == "no-go"
    way_back = claims["checks"][-1]
    assert way_back["state"] == "fails"
    assert "3 hours to install + 1 hour to check + 4 hours to go back = 8 hours" in way_back["note"]
    assert "6 hours" in way_back["note"]
    assert claims["decide_by"] == "Wed Mar 10"
    assert "Member portal 2.9" in claims["if_not"]


def test_states_are_go_no_go_or_not_yet_due(sample):
    states = {r["key"]: r["state"] for r in report(sample, 2)["rows"]}
    assert states["PRV-54"] == "go" and states["CLM-72"] == "no-go" and states["RPT-31"] == "not yet due"


def test_a_readiness_item_before_its_day_is_never_failed(sample):
    accepted = row(report(sample, 2), "RPT-31")["checks"][1]
    assert accepted["state"] == "not yet due"


def test_a_near_date_does_not_turn_a_failure_into_a_go():
    cal = calendar(release("X", old="2027-01-14", install_hours=9, test_finished=day("2027-01-08"),
                           accepted=day("2027-01-08"), approval="approved"))
    assert report(cal, 0)["rows"][0]["state"] == "no-go"


def test_an_overdue_item_fails():
    cal = calendar(release("X", old="2027-01-14", test_finished=day("2027-01-08"), approval="approved"),
                   today="2027-01-11")
    assert report(cal, 0)["rows"][0]["checks"][1]["state"] == "fails"


def test_an_empty_way_back_is_a_no_go_and_an_unrehearsed_one_has_an_owner():
    empty = calendar(release("X", backout_plan=""))
    assert report(empty, 0)["rows"][0]["state"] == "no-go"
    unrehearsed = calendar(release("X", backout_owner="X team lead"))
    assert "never rehearsed, lies with the X team lead" in report(unrehearsed, 0)["rows"][0]["checks"][-1]["note"]


@pytest.mark.parametrize("weeks", range(5))
def test_a_client_message_never_names_anyone_else(sample, weeks):
    for item in report(sample, weeks)["rows"]:
        if item["message"] is None:
            continue
        own = sample.release(item["key"])
        for other in sample.releases:
            if other.key != own.key:
                for word in (other.client, other.name, other.key, other.team + " "):
                    assert word not in item["message"], (item["key"], word)
        assert "another" not in item["message"] and "other customer" not in item["message"]


def test_a_date_at_risk_is_not_promised(sample):
    late = report(sample, 4)
    assert "not confirmed" in row(late, "ELG-80")["message"]
    assert "not confirmed" in row(report(sample, 2), "CLM-72")["message"]
    assert "not confirmed" not in row(report(sample, 2), "ELG-80")["message"]


def test_the_client_with_a_freeze_week_loses_three_weeks_for_two(sample):
    message = row(report(sample, 2), "ELG-80")["message"]
    assert "Thu Feb 4" in message and "Thu Feb 25" in message and "freeze" in message


def test_the_circle_is_reported_without_a_calendar():
    cal = calendar(release("X", waits_for=("Y",)), release("Y", waits_for=("X",)))
    data = report(cal, 0)
    assert data["rows"] == [] and "circle" in data["headline"]


def test_a_late_change_on_a_release_in_test_changes_nothing():
    cal = calendar(release("X", shared=True, test_started=day("2027-01-11")))
    assert cal.late(2).releases[0].ready == cal.releases[0].ready
    assert replace(cal).late(0) == cal


@pytest.mark.parametrize("weeks", range(5))
def test_the_excel_file_says_what_the_page_says(sample, weeks):
    data = report(sample, weeks)
    book = load_workbook(BytesIO(workbook(data)))
    assert book.sheetnames == ["Calendar", "Decisions", "Messages"]
    sheet = list(book["Calendar"].iter_rows(min_row=2, values_only=True))
    for line, item in zip(sheet, data["rows"], strict=True):
        assert line[0] == item["name"]
        assert line[2].date().isoformat() == item["old"] and line[3].date().isoformat() == item["new"]
        assert line[5] == item["state"]
    decisions = list(book["Decisions"].iter_rows(min_row=2, values_only=True))
    assert all(owner and when for _, owner, when in decisions)
    messages = [r[1] for r in book["Messages"].iter_rows(min_row=2, values_only=True)]
    assert messages == [r["message"] for r in data["rows"] if r["message"]]


@pytest.mark.parametrize("weeks", range(5))
def test_the_booked_calendar_draws_the_booked_nights(sample, weeks):
    assert all(r["bar"]["go"] == r["old"] for r in overview(sample, weeks)["releases"])
