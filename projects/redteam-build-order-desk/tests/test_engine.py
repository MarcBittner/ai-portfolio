"""Every expected number here was worked out by hand first."""
import itertools

import pytest
from helpers import build, make, report

from buildorder import engine
from buildorder.trust import extra_cases


def delivered(plan, order=()):
    return [round(x, 4) for x in engine.run(plan, order).delivered["r1"]]


def test_the_slowest_step_sets_the_pace():
    # Attacks 10 a week, grading 5 a week: 5, 10, 15, 20.
    run = engine.run(make(), [])
    assert [round(x) for x in run.delivered["r1"]][:4] == [5, 10, 15, 20]
    assert not run.on_time("r1")
    assert run.finish["r1"] == 4


def test_speeding_up_a_step_that_is_not_the_limit_changes_nothing():
    plan = make(builds=[build("agent", "attack", 0.5)])
    assert delivered(plan, ["agent"]) == delivered(plan)


def test_speeding_up_the_limit_starts_the_week_after_the_build_is_done():
    # Two engineers finish in week 1. From week 2 grading does 10 a week: 5, 15, 20.
    plan = make(builds=[build("grader", "grade", 0.5)])
    assert delivered(plan, ["grader"])[:3] == [5, 15, 20]
    assert engine.run(plan, ["grader"]).on_time("r1")


def test_a_grader_without_enough_evidence_first_spends_reviewer_hours():
    # 40 severe cases, none missed: 59 are needed for a 5% bar, so 19 more at 0.25 h = 4.75 h.
    # Half the reviewers' week is the most it may take: 2.5 h in week 2, 2.25 h in week 3, live in week 4.
    evidence = {"severe_checked": 40, "missed": 0, "bar": 0.05, "hours_per_case": 0.25}
    plan = make(builds=[build("grader", "grade", 0.5, evidence=evidence)])
    assert delivered(plan, ["grader"])[:4] == [5, 7.5, 10.25, 20]
    assert engine.run(plan, ["grader"]).live["grader"] == 4


def test_a_grader_that_misses_too_much_never_saves_an_hour():
    evidence = {"severe_checked": 100, "missed": 10, "bar": 0.05, "hours_per_case": 0.25}
    plan = make(builds=[build("grader", "grade", 0.5, evidence=evidence)])
    assert delivered(plan, ["grader"]) == delivered(plan)
    assert engine.run(plan, ["grader"]).live["grader"] is None


@pytest.mark.parametrize("checked,missed,bar,extra", [
    (59, 0, 0.05, 0), (58, 0, 0.05, 1), (93, 1, 0.05, 0), (124, 2, 0.05, 0), (123, 2, 0.05, None),
    (0, 0, 0.05, 59), (100, 10, 0.05, "never"), (20, 1, 0.05, "never")])
def test_severe_cases_needed_match_the_published_zero_one_two_failure_plans(checked, missed, bar, extra):
    got = extra_cases(checked, missed, bar)
    if extra == "never":
        assert got is None
    elif extra is None:
        assert got > 1  # one more clean case is not assumed: misses are expected to go on at the seen rate
    else:
        assert got == extra


def test_runs_are_held_until_the_isolated_sandbox_is_live():
    # Sandbox done in week 2, so runs start in week 3 with 20 attacks waiting; grading gives 5 a week.
    plan = make([report(due=5, requires=["box"])], [build("box", effort=4)])
    assert delivered(plan)[:4] == [0, 0, 0, 0]
    assert delivered(plan, ["box"])[:5] == [0, 0, 5, 10, 15]


def test_keeping_a_prototype_alive_costs_hours_until_it_is_hardened():
    plan = make(builds=[build("db", "write", 0.0, drain={"grade": 2})])
    assert delivered(plan)[:3] == [3, 6, 9]
    assert delivered(plan, ["db"])[:3] == [3, 8, 13]


def test_earliest_date_first_and_a_late_report_stops_blocking_the_others():
    # Grading 5 a week. r1 (scope 20, due 2) gets 10 and is late; r2 (scope 10, due 4) then goes first.
    plan = make([report(due=2), report("r2", scope=10, due=4)], attack=100)
    run = engine.run(plan, [])
    assert run.delivered["r1"][:2] == [5, 10]
    assert run.delivered["r2"][:4] == [0, 0, 5, 10]
    assert run.on_time("r2")


def test_work_cannot_start_before_the_model_arrives():
    assert delivered(make([report(start=3, due=5)]))[:4] == [0, 0, 5, 10]


def test_crew_limit_and_order_of_prerequisites():
    # Three engineers. a takes at most 2: done in week 2 (4 effort). The spare one starts c.
    # b needs a, so it starts in week 3.
    plan = make(builds=[build("a", effort=4), build("b", needs=["a"]), build("c", effort=2, crew=1)], engineers=3)
    built, crew = engine.schedule(plan, ["b", "a", "c"])
    assert built == {"a": 2, "c": 2, "b": 3}
    assert crew["a"][:3] == [2, 2, 0]
    assert crew["c"][:3] == [1, 1, 0]


def test_new_engineers_count_from_their_first_week():
    plan = make(builds=[build("a", effort=4, crew=3)],
                engineers=[{"from_week": 1, "count": 1}, {"from_week": 2, "count": 2}])
    assert engine.schedule(plan, ["a"])[0] == {"a": 2}


def test_best_order_picks_the_limit_and_leaves_the_rest():
    plan = make(builds=[build("agent", "attack", 0.8), build("grader", "grade", 0.5), build("runs", "run", 0.5)])
    assert engine.best(plan) == ["grader"]


def test_a_report_that_must_hold_beats_two_that_need_not():
    # Grading does 10 a week and all three fall in week 3. Without the box, b and c take 5 each and are kept.
    # With it (done in week 2), a comes first and takes all 10.
    def plan(must):
        return make([report("a", 10, 3, requires=["box"], must=must),
                     report("b", 5, 3, start=3), report("c", 5, 3, start=3)], [build("box", effort=4)], grade=10)
    assert engine.best(plan(False)) == []
    assert engine.best(plan(True)) == ["box"]


def test_best_order_agrees_with_trying_every_order():
    plan = make([report("r1", 24, 4), report("r2", 30, 6, domain="cyber", requires=["box"]), report("r3", 18, 7)],
                [build("agent", "attack", 0.5, effort=3), build("grader", "grade", 0.5, effort=4),
                 build("box", effort=3), build("db", "write", 0.3, drain={"grade": 1}), build("x", needs=["db"])],
                weeks=8, engineers=2, attack=14, grade=8)
    every = [o for n in range(6) for o in itertools.permutations([b.id for b in plan.builds], n)]
    top = max(engine.score(plan, engine.run(plan, o))[:3] for o in every)
    assert engine.score(plan, engine.run(plan, engine.best(plan)))[:3] == top


def test_the_way_out_for_a_late_report_is_checked_by_running_it():
    plan = make()
    way = engine.ways_out(plan, [], "r1")
    assert way == {"scope": 15, "due": 4}


def test_moving_a_date_past_the_horizon_is_not_offered():
    assert engine.ways_out(make([report(scope=500)]), [], "r1")["due"] is None


def test_the_limit_is_named_for_a_late_report():
    assert engine.limit(make(), [], "r1")["stage"] == "grade"
    held = make([report(due=5, requires=["box"])], [build("box", effort=4)])
    assert engine.limit(held, [], "r1")["stage"] == "hold"


def test_slip_says_how_far_estimates_may_be_wrong():
    # Effort 2 with 2 engineers; at 10% over it needs a second week, live in week 3: 5, 10, 20 still makes week 3.
    # At 2.1 times it would need a third week. The test stops at double.
    plan = make(builds=[build("grader", "grade", 0.5)])
    assert engine.slip(plan, ["grader"]) == 100
    # Scope 20 by week 3 with effort 4: done week 2 (5, 10, 20). Any overrun costs week 3: 15.
    assert engine.slip(make(builds=[build("grader", "grade", 0.5, effort=4)]), ["grader"]) == 0
