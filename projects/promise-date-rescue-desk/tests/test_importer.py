from datetime import date

import pytest

from rescuedesk import advice, importer

MON = date(2027, 1, 11)
HEAD = "ID,Title,Status,Estimate,Assignee,Project,Labels,Due Date,Started,Completed,Blocked by\n"


def read(text, sample):
    return importer.read(text, sample, MON)


def test_a_tracker_export_becomes_work_people_promises_and_history(sample):
    plan, report = read(HEAD + (
        "R-1,Stream,In progress,3,Lou,Alerts,pipeline,2027-02-05,2027-01-07,,\n"
        "R-2,Rule,Todo,2,Max,Alerts,rules,2027-02-10,,,R-1\n"
        "R-3,Inbox,Done,2,Max,Old,rules,2026-12-18,2026-12-10T08:00:00Z,2026-12-15T17:00:00Z,\n"
        "R-4,Idea,Backlog,,,,,,,,\n"), sample)
    assert [(i.id, i.owner, i.reviewer, i.days, i.after) for i in plan.items] == [
        ("R-1", "Lou", "Max", 3, []), ("R-2", "Max", "Lou", 2, ["R-1"])]
    assert [(p.name, p.due) for p in plan.promises] == [("Alerts", date(2027, 2, 10))], "the latest date of the project"
    # Thursday 10 to Tuesday 15 December, both included: 4 working days for an estimate of 2.
    assert [(h.estimate, h.actual) for h in plan.history] == [(2, 4)]
    assert {p.name: p.knows for p in plan.people} == {"Lou": ["pipeline"], "Max": ["rules"]}
    assert report["work"] == 2 and report["finished"] == 1
    assert report["skipped"] == ["Row 5 (Idea): status Backlog"]
    assert plan.handovers == [] and plan.decisions == []
    assert advice.review(plan, None)["basis"]["source"] == "default"


def test_a_french_spreadsheet_works_too(sample):
    plan, _ = read("Title;Owner;Reviewer;Days;Promise;Due\nStream;Lou;Max;2,5;Alerts;05/02/2027\n", sample)
    assert plan.items[0].days == 2.5 and plan.promises[0].due == date(2027, 2, 5) and plan.items[0].reviewer == "Max"


def test_known_people_keep_their_days_away_and_support_weeks(sample):
    plan, _ = read(HEAD + "R-1,A,Todo,3,Ines,Alerts,x,2027-02-05,,,\nR-2,B,Todo,3,Wanda,Alerts,y,2027-02-05,,,\n", sample)
    assert plan.person("Wanda").away == sample.person("Wanda").away
    assert "y" in plan.person("Wanda").knows
    assert {s.person for s in plan.support} == {"Ines", "Wanda"}


def test_rows_that_cannot_be_planned_are_named_with_the_reason(sample):
    _, report = read(HEAD + (
        "R-1,A,Todo,3,Lou,Alerts,x,2027-02-05,,,\nR-2,B,Todo,3,Max,Alerts,x,2027-02-05,,,\n"
        "R-3,C,Todo,,Max,Alerts,x,,,,\nR-4,D,Todo,2,,Alerts,x,,,,\nR-5,E,Todo,2,Max,Nodate,x,,,,\n"
        "R-6,F,Todo,2,Max,Past,x,2027-01-04,,,\nR-7,G,Todo,-1,Max,Alerts,x,,,,\n"), sample)
    assert report["skipped"] == [
        "Row 4 (C): no estimate", "Row 5 (D): no assignee", 'Row 6 (E): project "Nodate" has no due date',
        'Row 7 (F): the due date of project "Past" is before 2027-01-11', "Row 8 (G): the estimate must be above 0"]


@pytest.mark.parametrize("text, words", [
    ("", "empty"), ("hello", "column"), ("Title,Owner\nA,B\n", "column"),
    (HEAD + "R-1,A,Todo,x,Lou,Alerts,x,2027-02-05,,,\n", "estimate \"x\" is not a number"),
    (HEAD + "R-1,A,Todo,1,Lou,Alerts,x,someday,,,\n", "date \"someday\""),
    (HEAD + "R-1,A,Todo,1,Lou,Alerts,x,2027-02-05,,,\n", "two people"),
    (HEAD + "R-1,A,Backlog,1,Lou,Alerts,x,2027-02-05,,,\n", "no open work"),
    (HEAD + "".join(f"R-{n},A,Todo,1,P{n % 3},Alerts,x,2027-02-05,,,\n" for n in range(31)), "30"),
])
def test_a_list_that_cannot_be_read_says_why(text, words, sample):
    with pytest.raises(importer.Unreadable, match=words):
        read(text, sample)


def test_the_example_file_can_be_read(sample):
    plan, report = read(importer.EXAMPLE, sample)
    assert report["finished"] >= 8 and len(plan.items) >= 5
