import copy
from datetime import date
from pathlib import Path

import pytest

from yearplan import checker, planner, records

DATA = Path(__file__).resolve().parents[1] / "data"
A = "Admissions contacts program"
F = "Fundraising contacts program"


@pytest.fixture(scope="module")
def college():
    return records.load(DATA / "college")


def line(plan, program):
    return next(m for m in plan["money"] if m["label"] == program)


def changed(college, program, column, value):
    out = dict(college)
    out["programs"] = college["programs"].copy()
    out["programs"].loc[out["programs"]["program"] == program, column] = value
    return out


def test_a_saving_before_the_contracts_end_is_not_counted(college):
    # The fundraising contract runs to September 30: July to September are still paid.
    plan = planner.make(college, "admissions")
    assert line(plan, F)["plan"] == round(28800 * 3 / 12)
    assert plan["year_after"] == 28800 - plan["added_places"] * 1150


def test_moving_cost_is_in_the_sum(college):
    plan = planner.make(college, "admissions")
    assert any(m["plan"] == 9500 and m["budget"] == 0 for m in plan["money"])
    assert plan["total_plan"] == sum(m["plan"] for m in plan["money"])


def test_keep_both_loses_nothing_and_costs_the_budget(college):
    plan = planner.make(college, "both")
    assert plan["money"] and plan["losing"] == []
    assert plan["total_plan"] == plan["total_budget"]


def test_a_last_day_to_say_no_that_has_passed_gives_one_more_year(college):
    plan = planner.make(changed(college, F, "last_day_to_say_no", "2026-12-31"), "admissions")
    assert plan["extra_year"]
    assert line(plan, F)["plan"] == 28800


def test_a_step_in_a_busy_week_is_refused(college):
    plan = copy.deepcopy(planner.make(college, "admissions"))
    step = next(s for s in plan["steps"] if s["kind"] == "copy")
    step["start"], step["by"] = date(2027, 6, 20), date(2027, 7, 4)
    assert any("busy" in r for r in checker.refusals(college, plan))


def test_a_first_draft_in_a_busy_week_is_refused_and_repaired(college):
    late = changed(changed(college, F, "contract_end", "2027-12-31"), F, "last_day_to_say_no", "2027-09-30")
    plan = planner.make(late, "admissions")
    assert plan["refused"]
    assert checker.refusals(late, plan) == []


def test_every_plan_has_the_providers_step_and_at_most_eight(college):
    for choice in planner.CHOICES:
        plan = planner.make(college, choice)
        assert [s["kind"] for s in plan["steps"]].count("provider") == 1
        assert len(plan["steps"]) <= 8
        assert checker.refusals(college, plan) == []


def test_the_total_equals_the_second_parts_own_total_for_all_90_plans():
    folders = sorted((DATA / "practice").iterdir())
    assert len(folders) == 30
    for folder in folders:
        rec = records.load(folder)
        for choice in planner.CHOICES:
            plan = planner.make(rec, choice)
            assert plan["total_plan"] == checker.money_total(rec, plan), (folder.name, choice)
            assert checker.refusals(rec, plan) == [], (folder.name, choice)
