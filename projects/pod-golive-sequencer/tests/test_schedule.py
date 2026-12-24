"""Every expected date here was worked out on paper. Day 0 is Monday 1 March 2027."""
import pytest

from podplan.plan import PlanError, plan_from_text
from podplan.schedule import schedule

IMPLS = "id,name,promised,sow_hours,spent_hours\nA,Alpha,2027-03-16,100,40\n"
PEOPLE = "id,name,skills,hours_per_day,off\nd1,Data 1,data,6,\nd2,Data 2,data,6,\nq1,QA,quality,6,\n"
FEEDS = "id,implementation,name,required,state,expected\n"
TASKS = "id,implementation,name,skill,person,hours,after,feed,from_spec,real_data\n"


def make(tasks, impls=IMPLS, people=PEOPLE, feeds=FEEDS, today="2027-03-01", holidays=""):
    return plan_from_text(today, holidays, impls, people, feeds, TASKS + tasks)


def days(result, task):
    t = result["tasks"][task]
    return t["start"], t["finish"]


def test_one_person_works_one_task_at_a_time_in_plan_order():
    # 12 h at 6 h a day is Mon-Tue; 7 h needs two days, Wed-Thu.
    r = schedule(make("t1,A,First,data,d1,12,,,no,no\nt2,A,Second,data,d1,7,,,no,no\n"))
    assert days(r, "t1") == ("2027-03-01", "2027-03-02")
    assert days(r, "t2") == ("2027-03-03", "2027-03-04")
    assert r["tasks"]["t2"]["held_by"] == {"kind": "person", "task": "t1", "person": "d1"}


def test_weekend_holiday_and_leave_are_not_worked():
    # Leave Tue-Wed and a Friday holiday: 18 h run Mon, Thu, then Mon 8 March.
    people = "id,name,skills,hours_per_day,off\nd1,Data 1,data,6,2027-03-02..2027-03-03\n"
    r = schedule(make("t1,A,First,data,d1,18,,,no,no\n", people=people, holidays="2027-03-05"))
    assert days(r, "t1") == ("2027-03-01", "2027-03-08")


def test_a_task_waits_for_the_file_and_starts_the_day_after_it_arrives():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-04\n"
    r = schedule(make("t1,A,Map file,data,d1,6,,f1,yes,no\n", feeds=feeds))
    assert days(r, "t1") == ("2027-03-05", "2027-03-05")
    assert r["tasks"]["t1"]["held_by"] == {"kind": "feed", "feed": "f1"}


def test_a_file_that_is_overdue_cannot_arrive_in_the_past():
    # Expected last week and still not accepted: tomorrow at the earliest, so work starts Wednesday.
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-02-24\n"
    r = schedule(make("t1,A,Map file,data,d1,6,,f1,yes,no\n", feeds=feeds))
    assert days(r, "t1") == ("2027-03-03", "2027-03-03")


def test_short_work_fills_a_gap_while_the_person_waits():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-04\n"
    r = schedule(make("t1,A,Map file,data,d1,6,,f1,yes,no\nt2,A,Runbook,data,d1,12,,,no,no\n", feeds=feeds))
    assert days(r, "t2") == ("2027-03-01", "2027-03-02")


def test_a_task_pauses_for_work_that_ranks_higher():
    # t1 needs Thu 4 once the file is here. t2 runs Mon to Wed, pauses Thu, ends Fri.
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-03\n"
    r = schedule(make("t1,A,Map file,data,d1,6,,f1,yes,no\nt2,A,Runbook,data,d1,24,,,no,no\n", feeds=feeds))
    assert r["tasks"]["t2"]["days"] == ["2027-03-01", "2027-03-02", "2027-03-03", "2027-03-05"]
    assert r["tasks"]["t2"]["paused_for"] == ["t1"]


def test_a_start_pushed_back_by_time_off_says_so():
    people = "id,name,skills,hours_per_day,off\nd1,Data 1,data,6,2027-03-01..2027-03-02\n"
    r = schedule(make("t1,A,First,data,d1,6,,,no,no\n", people=people))
    assert (r["tasks"]["t1"]["start"], r["tasks"]["t1"]["time_off"]) == ("2027-03-03", True)


def test_go_live_holds_the_promised_day_or_moves_to_the_next_tuesday_to_thursday():
    # 66 h = 11 days, Mon 1 to Mon 15 March: ready the day before, so Tue 16 holds with nothing spare.
    a = schedule(make("t1,A,Work,data,d1,66,,,no,no\n"))["implementations"]["A"]
    assert (a["forecast"], a["days_late"], a["spare_days"]) == ("2027-03-16", 0, 0)
    # 72 h ends on Tue 16 itself: Wed 17, one day late.
    b = schedule(make("t1,A,Work,data,d1,72,,,no,no\n"))["implementations"]["A"]
    assert (b["forecast"], b["days_late"], b["spare_days"]) == ("2027-03-17", 1, -1)
    # 84 h ends Thu 18: Friday and Monday are no go-live days, so Tue 23, five working days late.
    c = schedule(make("t1,A,Work,data,d1,84,,,no,no\n"))["implementations"]["A"]
    assert (c["forecast"], c["days_late"]) == ("2027-03-23", 5)


def test_the_chain_names_what_holds_the_date_from_first_cause_to_go_live():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-10\n"
    r = schedule(make("t1,A,Map file,data,d1,6,,f1,yes,no\nt0,A,Easy,data,d2,6,,,no,no\n"
                      "t2,A,Audit,quality,q1,24,t1;t0,,no,yes\n", feeds=feeds))
    # File Wed 10, map Thu 11, audit Fri 12 to Wed 17, go-live Thu 18.
    a = r["implementations"]["A"]
    assert a["forecast"] == "2027-03-18"
    assert a["chain"] == ["t1", "t2"]


def test_hours_forecast_is_spent_plus_remaining():
    a = schedule(make("t1,A,Work,data,d1,66,,,no,no\n"))["implementations"]["A"]
    assert (a["forecast_hours"], a["hours_over"]) == (106, 6)


@pytest.mark.parametrize("tasks,words", [
    ("t1,A,One,data,d1,6,t2,,no,no\nt2,A,Two,data,d1,6,t1,,no,no\n", "circle"),
    ("t1,A,One,data,d1,6,t9,,no,no\n", "t9"),
    ("t1,A,One,data,q1,6,,,no,no\n", "skill"),
    ("t1,A,One,data,d1,-2,,,no,no\n", "hours"),
    ("t1,A,One,data,d1,nan,,,no,no\n", "hours"),
    ("t1,Z,One,data,d1,6,,,no,no\n", "Z"),
    ("t1,A,One,data,d1,6,,f9,no,no\n", "f9"),
    ("t1,A,One,data,d1,6,,,no,no\nt1,A,Two,data,d1,6,,,no,no\n", "twice"),
    ("", "at least one task"),
])
def test_a_plan_that_cannot_be_scheduled_is_refused_in_plain_words(tasks, words):
    with pytest.raises(PlanError) as e:
        make(tasks)
    assert words in str(e.value)
