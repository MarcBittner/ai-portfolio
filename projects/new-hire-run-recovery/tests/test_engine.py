"""The run against systems that fail. Dates were counted by hand on a 2026 calendar; 15 October is a Thursday."""
from datetime import date

import pytest

from hirerun import systems
from hirerun.calendar import add_days, first_payday, monday_on_or_after, payroll_cutoff
from hirerun.engine import NotAllowed, approve, next_day, plan, repeat_blindly, run, settle, verdict
from hirerun.sample import new_hire, sample_world, world_on

D = date.fromisoformat


def fresh(start="2026-11-02", salary=62000, approved=64000, today="2026-10-15", **facts):
    w = world_on(D(today))
    w.hires.append(new_hire("h1", "Ada Quill", "Support agent", "Rosa Benn", D(start), salary, approved, **facts))
    return w


def kinds(w, h="h1"):
    return {a.step: a.kind for a in plan(w, h)}


def orders(w, live=True):
    return [r for r in w.records if r.system == "laptop" and (not live or r.state != "cancelled")]


@pytest.mark.parametrize("day,n,expected", [("2026-10-15", 1, "2026-10-16"), ("2026-10-16", 1, "2026-10-19"),
                                            ("2026-10-15", 7, "2026-10-26"), ("2026-11-02", -1, "2026-10-30")])
def test_working_days(day, n, expected):
    assert add_days(D(day), n) == D(expected)


def test_paydays_and_cutoff():
    # 31 October 2026 is a Saturday, so that payday is Friday the 30th. Five working days before it is the 23rd.
    assert first_payday(D("2026-10-19"), D("2026-10-15")) == D("2026-10-30")
    assert payroll_cutoff(D("2026-10-30")) == D("2026-10-23")
    assert first_payday(D("2026-10-19"), D("2026-10-23")) == D("2026-10-30")
    # Enrolled one working day after the cutoff: the 15th of November is a Sunday, paid on Friday the 13th.
    assert first_payday(D("2026-10-19"), D("2026-10-26")) == D("2026-11-13")
    assert monday_on_or_after(D("2026-11-04")) == D("2026-11-09")


def test_a_clean_run_finishes_each_step_once_and_a_second_run_does_nothing():
    w = fresh()
    run(w, "h1")
    assert set(kinds(w).values()) == {"keep"} and verdict(w, "h1").ready
    before = len(w.records), len(w.journal)
    run(w, "h1")
    assert (len(w.records), len(w.journal)) == before


@pytest.mark.parametrize("fault", ["lost_request", "lost_answer"])
def test_a_timeout_is_looked_up_before_anything_is_sent_again(fault):
    w = fresh()
    w.faults["laptop"] = fault
    run(w, "h1")
    assert kinds(w)["laptop"] == "look_up" and not verdict(w, "h1").ready
    assert len(orders(w)) == (1 if fault == "lost_answer" else 0)
    run(w, "h1")
    assert len(orders(w)) == 1 and kinds(w)["laptop"] == "keep"


def test_other_steps_go_on_while_one_is_unknown_but_its_followers_wait():
    w = fresh()
    w.faults["account"] = "lost_request"
    run(w, "h1")
    k = kinds(w)
    assert k["account"] == "look_up" and k["access"] == "wait" and k["payroll"] == "keep" and k["laptop"] == "keep"


def test_repeating_blindly_orders_twice_and_the_next_run_cancels_the_extra():
    w = fresh()
    w.faults["laptop"] = "lost_answer"
    run(w, "h1")
    repeat_blindly(w, "h1", "laptop")
    assert len(orders(w)) == 2
    assert kinds(w)["laptop"] == "look_up"  # the run cannot know of a second order before it asks
    first = orders(w)[0].id
    run(w, "h1")
    assert [r.id for r in orders(w)] == [first]


def test_withdrawal_during_an_unknown_order_finds_and_cancels_it():
    w = fresh()
    w.faults["laptop"] = "lost_answer"
    run(w, "h1")
    w.hire("h1").facts.withdrawn = True
    run(w, "h1")
    assert not [r for r in w.records if r.state not in ("cancelled",)]


def test_withdrawal_undoes_followers_before_what_they_stand_on():
    w = fresh()
    run(w, "h1")
    w.hire("h1").facts.withdrawn = True
    start = len(w.journal)
    run(w, "h1")
    order = [e.step for e in w.journal[start:] if e.outcome == "done"]
    assert order.index("access") < order.index("account") < order.index("people")


def test_a_refusal_is_not_an_unknown_and_is_tried_again():
    w = fresh()
    w.faults["payroll"] = "refuse"
    run(w, "h1")
    assert kinds(w)["payroll"] == "create" and "refused" in w.journal[-1].note + "".join(e.note for e in w.journal)
    run(w, "h1")
    assert kinds(w)["payroll"] == "keep"


def test_salary_over_the_approved_amount_stops_money_steps_only():
    w = fresh(salary=128000, approved=120000)
    run(w, "h1")
    k = kinds(w)
    assert k["budget"] == k["payroll"] == "wait_finance" and k["account"] == "keep" and k["laptop"] == "keep"
    approve(w, "h1", 128000)
    run(w, "h1")
    assert verdict(w, "h1").ready


def test_approval_counts_for_that_amount_only():
    w = fresh(salary=128000, approved=120000)
    approve(w, "h1", 128000)
    run(w, "h1")
    w.hire("h1").facts.salary = 131000
    assert kinds(w)["payroll"] == "wait_finance"
    w.hire("h1").facts.salary = 119000
    assert kinds(w)["payroll"] == "update"
    with pytest.raises(NotAllowed):
        approve(w, "h1", 128000)


def test_new_start_date_updates_what_holds_the_date_and_keeps_the_laptop():
    w = fresh()
    run(w, "h1")
    w.hire("h1").facts.start = D("2026-11-09")
    k = kinds(w)
    assert {s for s, a in k.items() if a == "update"} == {"people", "budget", "payroll", "account", "access", "orientation"}
    assert k["laptop"] == "keep"
    run(w, "h1")
    assert set(kinds(w).values()) == {"keep"} and len(orders(w)) == 1


def test_laptop_that_arrives_too_late_gets_a_loaner_and_loses_it_when_the_date_moves_back():
    w = fresh(start="2026-10-26")  # ordered on the 15th it arrives on the 26th, needed on Friday the 23rd
    run(w, "h1")
    assert kinds(w)["loaner"] == "keep" and verdict(w, "h1").ready
    w.hire("h1").facts.start = D("2026-10-27")
    assert kinds(w)["loaner"] == "undo"


def test_other_laptop_before_and_after_shipping():
    w = fresh()
    run(w, "h1")
    w.hire("h1").facts.laptop = "Mac"
    assert kinds(w)["laptop"] == "replace"
    run(w, "h1")
    assert [r.payload["model"] for r in orders(w)] == ["Mac"]
    for _ in range(3):
        next_day(w)
    w.hire("h1").facts.laptop = "Windows"
    assert kinds(w)["laptop"] == "person"
    run(w, "h1")
    assert [r.payload["model"] for r in orders(w)] == ["Mac"]
    settle(w, "h1", "laptop")
    run(w, "h1")
    assert [r.payload["model"] for r in orders(w)] == ["Windows"]


def test_a_system_that_stays_down_keeps_the_step_unknown():
    w = fresh()
    w.faults["laptop"] = "down"
    run(w, "h1")
    run(w, "h1")
    assert kinds(w)["laptop"] == "look_up" and not orders(w)
    w.faults.clear()
    run(w, "h1")
    assert len(orders(w)) == 1


def test_replacement_that_dies_between_cancel_and_order_is_finished_later():
    w = fresh()
    run(w, "h1")
    w.hire("h1").facts.laptop = "Mac"
    w.faults["laptop"] = "lost_answer"
    run(w, "h1")
    assert kinds(w)["laptop"] == "look_up"
    run(w, "h1")
    assert [r.payload["model"] for r in orders(w)] == ["Mac"]


def test_payroll_change_after_the_cutoff_needs_a_person():
    w = fresh(start="2026-10-19")
    run(w, "h1")
    while w.today <= D("2026-10-23"):
        next_day(w)
    w.hire("h1").facts.salary = 63000
    assert kinds(w)["payroll"] == "person"
    settle(w, "h1", "payroll")
    assert kinds(w)["payroll"] == "keep"


def test_a_day_passing_changes_no_finished_step():
    w = fresh()
    run(w, "h1")
    for _ in range(15):
        next_day(w)
        assert set(kinds(w).values()) == {"keep"}


def test_verdict_explains_what_is_late():
    w = fresh(start="2026-10-16")
    w.faults["account"] = "refuse"
    run(w, "h1")
    v = verdict(w, "h1")
    assert not v.ready and any("Account" in r for r in v.reasons)


def test_settle_and_repeat_only_where_they_make_sense():
    w = fresh()
    run(w, "h1")
    for wrong in (settle, repeat_blindly):
        with pytest.raises(NotAllowed):
            wrong(w, "h1", "laptop")


def test_sample_world_comes_from_the_engine():
    w = sample_world()
    assert kinds(w, "h1")["laptop"] == "look_up" and len([r for r in orders(w) if r.ref == "h1"]) == 1
    assert kinds(w, "h2")["payroll"] == "wait_finance"
    assert verdict(w, "h3").ready
    assert {r.system for r in w.records} <= set(systems.NAMES)


def test_sending_again_does_not_get_round_finance():
    w = fresh()
    w.faults["payroll"] = "lost_request"
    run(w, "h1")
    w.hire("h1").facts.salary = 128000
    with pytest.raises(NotAllowed):
        repeat_blindly(w, "h1", "payroll")
    assert not [r for r in w.records if r.system == "payroll"]


def test_many_blind_repeats_leave_a_state_the_server_still_accepts():
    w = fresh()
    w.faults["laptop"] = "lost_answer"
    run(w, "h1")
    for _ in range(80):
        repeat_blindly(w, "h1", "laptop")
    run(w, "h1")
    assert len(orders(w)) == 1
    type(w).model_validate(w.model_dump())
