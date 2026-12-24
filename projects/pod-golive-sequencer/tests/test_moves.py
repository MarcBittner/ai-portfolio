from test_schedule import FEEDS, PEOPLE, make

from podplan.moves import advise, apply_moves, latest_arrivals
from podplan.note import write_note
from podplan.schedule import schedule

TWO = "id,name,promised,sow_hours,spent_hours\nA,Alpha,2027-03-16,100,40\nB,Beta,2027-03-10,60,20\n"


def late(plan):
    return {k: v["days_late"] for k, v in schedule(plan)["implementations"].items()}


def test_doing_a_task_first_moves_it_in_the_order():
    p = make("t1,A,First,data,d1,12,,,no,no\nt2,A,Second,data,d1,6,,,no,no\n")
    q = apply_moves(p, [{"type": "before", "task": "t2", "other": "t1"}])
    r = schedule(q)
    assert r["tasks"]["t2"]["start"] == "2027-03-01"
    assert r["tasks"]["t1"]["start"] == "2027-03-02"
    assert schedule(p)["tasks"]["t1"]["start"] == "2027-03-01", "the plan passed in is not changed"


def test_handing_a_task_over_costs_four_hours():
    p = make("t1,A,First,data,d1,12,,,no,no\n")
    r = schedule(apply_moves(p, [{"type": "assign", "task": "t1", "person": "d2"}]))
    assert r["tasks"]["t1"]["person"] == "d2"
    assert r["tasks"]["t1"]["hours"] == 16
    assert r["tasks"]["t1"]["finish"] == "2027-03-03"


def test_building_from_the_spec_starts_now_and_the_audit_waits_for_the_retest():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-10\n"
    p = make("t1,A,Map file,data,d1,24,,f1,yes,no\nt2,A,Model,data,d1,12,t1,,no,no\n"
             "t3,A,Audit,quality,q1,6,t2,,no,yes\n", feeds=feeds)
    # As planned: map Thu 11 to Tue 16, model Wed-Thu, audit Fri 19, go-live Tue 23 March.
    assert schedule(p)["implementations"]["A"]["forecast"] == "2027-03-23"
    r = schedule(apply_moves(p, [{"type": "spec", "task": "t1"}]))
    # Build Mon 1 to Thu 4, model Fri 5 to Mon 8, retest of 6 h (a quarter of 24) Thu 11, audit Fri 12.
    assert (r["tasks"]["t1"]["start"], r["tasks"]["t1"]["finish"]) == ("2027-03-01", "2027-03-04")
    assert r["tasks"]["t2"]["finish"] == "2027-03-08"
    assert (r["tasks"]["t1-retest"]["start"], r["tasks"]["t1-retest"]["hours"]) == ("2027-03-11", 6)
    assert r["tasks"]["t3"]["start"] == "2027-03-12"
    assert r["implementations"]["A"]["days_late"] == 0
    assert r["implementations"]["A"]["forecast_hours"] == 40 + 24 + 12 + 6 + 6


def test_leaving_a_file_out_drops_its_work_and_needs_a_change_request():
    feeds = FEEDS + "f1,A,Second pharmacy,no,waiting,2027-04-10\n"
    p = make("t0,A,Hub,data,d1,6,,,no,no\nt1,A,Map file,data,d1,24,t0,f1,yes,no\nt2,A,Audit,quality,q1,6,t1,,no,yes\n",
             feeds=feeds)
    q = apply_moves(p, [{"type": "drop", "feed": "f1"}])
    r = schedule(q)
    assert "t1" not in r["tasks"]
    assert r["tasks"]["t2"]["start"] == "2027-03-02", "the audit now follows what the dropped task followed"
    assert r["implementations"]["A"]["left_out"] == ["Second pharmacy"]
    assert r["implementations"]["A"]["change_request"]


def test_a_required_file_is_never_offered_to_be_left_out():
    feeds = FEEDS + "f1,A,Main pharmacy,yes,waiting,2027-04-10\n"
    p = make("t1,A,Map file,data,d1,24,,f1,yes,no\n", feeds=feeds)
    a = advise(p)
    assert all(m["type"] != "drop" for o in a["options"] for m in o["moves"])
    assert a["best"]["tier"] == "late", "no move can hold the date, and the advice says so"


def test_the_move_that_saves_one_and_sinks_the_other_loses():
    # Alpha: d1 is busy with a long task. Beta's d2 has no spare day.
    # Handing Alpha's t2 to d2 saves Alpha and makes Beta late. Doing t2 before t1 costs nobody.
    p = make("b1,B,Beta work,data,d2,42,,,no,no\nt1,A,Runbook,data,d1,30,,,no,no\n"
             "t2,A,Model,data,d1,24,,,no,no\nt3,A,Audit,quality,q1,18,t2,,no,yes\n", impls=TWO)
    # b1: 7 days, Mon 1 to Tue 9, go-live Wed 10 holds. t2 Mon 8 to Thu 11, audit Fri 12 to Tue 16: Alpha late.
    assert late(p) == {"A": 1, "B": 0}
    assert late(apply_moves(p, [{"type": "assign", "task": "t2", "person": "d2"},
                                {"type": "before", "task": "t2", "other": "b1"}])) == {"A": 0, "B": 5}
    best = advise(p)["best"]
    assert best["tier"] == "holds"
    assert best["moves"] == [{"type": "before", "task": "t2", "other": "t1"}]


def test_a_plan_that_holds_needs_no_move():
    a = advise(make("t1,A,First,data,d1,12,,,no,no\n"))
    assert a["best"] is None


def test_a_contract_neutral_move_beats_a_change_request_and_hours_over_the_sow_need_one():
    # Handing over 4 h pushes Alpha past its SOW hours: 40 + 57 + 4 = 101 of 100.
    impls = TWO.replace("2027-03-16,100,40", "2027-03-10,100,40").replace("Beta,2027-03-10", "Beta,2027-03-16")
    p = make("b1,B,Beta work,data,d1,24,,,no,no\nt1,A,Model,data,d1,33,,,no,no\nt9,A,Later,quality,q1,24,,,no,no\n",
             impls=impls)
    r = schedule(apply_moves(p, [{"type": "assign", "task": "t1", "person": "d2"}]))["implementations"]["A"]
    assert (r["hours_over"], r["change_request"]) == (1, True)
    best = advise(p)["best"]
    assert best["moves"] == [{"type": "before", "task": "t1", "other": "b1"}]
    handed_over = next(o for o in advise(p)["options"] if o["moves"] == [{"type": "assign", "task": "t1", "person": "d2"}])
    assert handed_over["tier"] == "change request"


def test_people_without_the_skill_are_never_offered():
    people = PEOPLE + "x,Other,app,6,\n"
    p = make("t1,A,Model,data,d1,90,,,no,no\n", people=people)
    for o in advise(p)["options"]:
        assert all(m.get("person") != "x" for m in o["moves"])


def test_the_latest_file_date_that_still_holds():
    # Map 6 h the day after arrival, go-live Tue 16: work must end Mon 15, so the file may come Fri 12 or the weekend.
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-03\nf2,A,Unused file,yes,waiting,2027-03-03\n"
    p = make("t1,A,Map file,data,d1,6,,f1,yes,no\n", feeds=feeds)
    assert latest_arrivals(p) == {"f1": "2027-03-12", "f2": None}


def test_no_latest_date_once_the_go_live_is_already_late():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-20\n"
    assert latest_arrivals(make("t1,A,Map file,data,d1,6,,f1,yes,no\n", feeds=feeds)) == {"f1": "2027-03-12"}
    assert latest_arrivals(make("t1,A,Map file,data,d1,90,,f1,yes,no\n", feeds=feeds)) == {"f1": None}


def test_a_second_move_that_adds_nothing_is_not_shown():
    feeds = FEEDS + "f1,A,Second pharmacy,no,waiting,2027-04-10\n"
    p = make("t0,A,Hub,data,d1,6,,,no,no\nt1,A,Map file,data,d1,24,t0,f1,yes,no\nt2,A,Audit,quality,q1,6,t1,,no,yes\n",
             feeds=feeds)
    a = advise(p)
    assert a["best"]["tier"] == "change request"
    assert all(len(o["moves"]) == 1 for o in a["options"])


def test_a_move_that_makes_it_later_is_called_worse():
    # 96 h is 16 days, to Mon 22, go-live Tue 23. With 4 h handover it is 17 days, to Tue 23, go-live Wed 24.
    a = advise(make("t1,A,Model,data,d1,96,,,no,no\n"))
    assert a["best"] is None
    assert a["options"][0]["why"].startswith("Makes it worse")


def test_two_checks_on_real_data_in_a_row_both_wait_for_the_retest():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-03-10\n"
    p = make("t1,A,Map file,data,d1,24,,f1,yes,no\nt2,A,Audit,quality,q1,6,t1,,no,yes\n"
             "t3,A,Sign-off,quality,q1,6,t2,,no,yes\n", feeds=feeds)
    r = schedule(apply_moves(p, [{"type": "spec", "task": "t1"}]))
    # Retest Thu 11, audit Fri 12, sign-off Mon 15.
    assert (r["tasks"]["t2"]["start"], r["tasks"]["t3"]["start"]) == ("2027-03-12", "2027-03-15")
    assert advise(p)["best"]


def test_hours_added_to_a_plan_already_over_its_sow_need_a_change_request():
    # 95 spent + 60 h is 55 over already. t2 with d1 waits for t1: 4 + 6 days. Handed over it takes 7 days: holds.
    p = make("t1,A,First,data,d1,24,,,no,no\nt2,A,Second,data,d1,48,,,no,no\n",
             impls="id,name,promised,sow_hours,spent_hours\nA,Alpha,2027-03-16,100,95\n")
    give = next(o for o in advise(p)["options"] if o["moves"] == [{"type": "assign", "task": "t2", "person": "d2"}])
    assert give["tier"] == "change request"
    assert "over its SOW" in give["why"]


def test_a_move_without_new_hours_is_not_called_inside_the_sow_when_the_plan_is_over_it():
    impls = "id,name,promised,sow_hours,spent_hours\nA,Alpha,2027-03-10,10,95\nB,Beta,2027-03-16,900,0\n"
    p = make("b1,B,Beta work,data,d1,24,,,no,no\nt1,A,Model,data,d1,33,,,no,no\n", impls=impls)
    best = advise(p)["best"]
    assert (best["tier"], best["moves"][0]["type"]) == ("holds", "before")
    assert best["why"] == "Every date holds, with no new change request."


def test_giving_away_the_work_that_interrupts_a_late_task_is_tried():
    # t2 (54 h) needs 9 days but pauses 3 days for t1, whose file comes Wed 3: ends Tue 16, a day late.
    feeds = FEEDS + "f1,A,Dispense file,yes,accepted,2027-03-01\nf2,A,Second file,yes,waiting,2027-03-03\n"
    p = make("t1,A,Map file,data,d1,18,,f2,no,no\nt2,A,Model,data,d1,54,,,no,no\n", feeds=feeds)
    assert late(p) == {"A": 1}
    moves = [o["moves"] for o in advise(p, keep=50)["options"]]
    assert [{"type": "assign", "task": "t1", "person": "d2"}] in moves


def test_the_note_does_not_expect_a_file_on_a_day_that_has_passed():
    feeds = FEEDS + "f1,A,Dispense file,yes,waiting,2027-02-24\n"
    p = make("t1,A,Map file,data,d1,90,,f1,yes,no\n", feeds=feeds)
    note = write_note(p, schedule(p), [], latest_arrivals(p))
    assert "was due Wednesday 24 February. The plan counts on the next working day." in note
