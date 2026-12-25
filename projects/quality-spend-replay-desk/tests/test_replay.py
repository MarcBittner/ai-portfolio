"""Expected hours and defects were worked out by hand on a few changes."""
from itertools import combinations

import pytest

from replaydesk.plan import best_plan, evaluate, plan_report
from replaydesk.records import Change, RecordError, read_changes
from replaydesk.replay import OPTIONS, Rules, replay

HEAD = ("change,area,author,risk,review_hours,ci_hours,reruns,affected_share,manual_test_hours,release_wait_hours,"
        "defect,found_by,repair_hours,cause,note")


def change(**kw):
    d = {"id": "A-1", "area": "Payments", "author": "ai", "risk": "low", "review": 10.0, "ci": 2.0, "reruns": 1, "affected": 0.25, "manual": 4.0, "wait": 6.0,
             "defect": "none", "found_by": "", "repair": 0.0, "cause": "", "note": "", "line": 2}
    return Change(**{**d, **kw})


R = Rules(catch=1.0)


def hours(*options, **kw):
    return replay([change(**kw)], set(options), R).hours


def test_review_and_pipeline_run_side_by_side():
    # max(review 10, pipeline 2 x 2 runs = 4) + manual 4 + release 6
    assert hours() == 20
    assert hours(review=3.0) == 14


def test_a_faster_pipeline_saves_nothing_while_review_is_the_longer_wait():
    assert hours("affected_tests") == 20
    assert hours("flaky_tests") == 20
    # with review at 3 h: pipeline 4 h -> 2 h without reruns, so review is now the longer wait
    assert hours("flaky_tests", review=3.0) == 13
    # a quarter of the tests: 2 x 0.25 x 2 runs = 1 h, review 3 h is longer
    assert hours("affected_tests", review=3.0) == 13


def test_ai_review_replaces_the_wait_only_for_low_risk():
    # review 0.5, pipeline 4
    assert hours("ai_review") == 14
    assert hours("ai_review", risk="high") == 20
    assert hours("ai_review", "flaky_tests") == 12


def test_release_on_demand_and_automated_checks():
    assert hours("release_on_demand") == 14.5
    assert hours("auto_checks") == 16.5


def defects(changes, *options, catch=1.0):
    r = replay(changes, set(options), Rules(catch=catch))
    return r.major, r.minor


def test_new_tests_catch_only_what_they_look_at():
    found = [change(defect="major", found_by="customer", cause="contract"), change(defect="minor", found_by="customer", cause="money"),
             change(defect="major", found_by="customer", cause="")]
    assert defects(found) == (2, 1)
    assert defects(found, "contract_tests") == (1, 1)
    assert defects(found, "money_tests") == (2, 0)
    assert defects(found, "contract_tests", catch=0.7) == (pytest.approx(1.3), 1)


def test_a_gate_that_is_removed_lets_its_catches_through():
    by_review = [change(defect="major", found_by="review", cause="contract")]
    assert defects(by_review) == (0, 0)
    assert defects(by_review, "ai_review", catch=0.7) == (pytest.approx(1.0), 0)
    assert defects([change(defect="major", found_by="review", cause="contract", risk="high")], "ai_review") == (0, 0)
    # contract tests stand behind the lighter review and catch 70 of 100
    assert defects(by_review, "ai_review", "contract_tests", catch=0.7) == (pytest.approx(0.3), 0)
    by_hand = [change(defect="major", found_by="manual", cause="screen"), change(defect="major", found_by="manual", cause="money")]
    # automated screen checks see screens, not amounts
    assert defects(by_hand, "auto_checks", catch=0.7) == (pytest.approx(1.3), 0)
    assert defects(by_hand, "auto_checks", "money_tests", catch=0.7) == (pytest.approx(0.6), 0)


def test_two_tests_for_the_same_cause_are_not_counted_twice():
    c = [change(defect="major", found_by="manual", cause="screen")]
    assert defects(c, "auto_checks", catch=0.7) == (pytest.approx(0.3), 0)


AREAS = {
    "Payments": [change(id=f"P{i}", defect="major", found_by="customer", cause="money") for i in range(3)] + [change(id="P9")],
    "Direct": [change(id=f"D{i}", area="Direct", review=1.0, ci=6.0, reruns=2) for i in range(4)],
}
COSTS = {o: 4 for o in OPTIONS}


def test_plan_meets_the_defect_limit_before_it_buys_speed():
    limits = {"Payments": 0, "Direct": 0}
    small = best_plan(AREAS, COSTS, 4, limits, R)
    assert small == {"Payments": {"money_tests"}, "Direct": set()}
    assert best_plan(AREAS, COSTS, 0, limits, R) == {"Payments": set(), "Direct": set()}
    # with the limit already met, 4 weeks go to the most hours: 18 h pipeline -> 4.5 h with a quarter of the tests, 6 h without reruns
    assert best_plan(AREAS, COSTS, 4, {"Payments": 3, "Direct": 0}, R) == {"Payments": set(), "Direct": {"affected_tests"}}


def test_plan_equals_brute_force():
    """All plans of two areas compared one by one against the planner."""
    limits = {"Payments": 1, "Direct": 0}
    costs = {o: i + 2 for i, o in enumerate(OPTIONS)}
    sets = [frozenset(c) for n in range(len(OPTIONS) + 1) for c in combinations(OPTIONS, n)]
    for budget in (5, 11, 17):
        def key(pair):
            e = evaluate(AREAS, dict(zip(AREAS, pair, strict=True)), costs, limits, R)
            return (round(e["excess"], 6), round(e["hours"], 6), e["weeks"])
        best = min(key((a, b)) for a in sets for b in sets if sum(costs[o] for s in (a, b) for o in s) <= budget)
        got = best_plan(AREAS, costs, budget, limits, R)
        assert key(tuple(got.values())) == best


def test_report_names_what_the_limit_would_cost():
    r = plan_report(AREAS, COSTS, 0, {"Payments": 0, "Direct": 0}, R)
    assert not r["limits_met"] and r["weeks_needed"] == 4
    impossible = {"Payments": [change(defect="major", found_by="customer", cause="")]}
    assert plan_report(impossible, COSTS, 0, {"Payments": 0}, R)["weeks_needed"] is None


def test_records_name_line_and_fault():
    good = "A-1,Payments,ai,low,10,2,1,0.25,4,6,none,,,,"
    assert read_changes(f"{HEAD}\n{good}")[0].review == 10
    for bad, words in (("A-1,Payments,robot,low,10,2,1,0.25,4,6,none,,,,", "author"), ("A-1,Payments,ai,low,x,2,1,0.25,4,6,none,,,,", "review_hours"),
                       ("A-1,Payments,ai,low,10,2,1,25,4,6,none,,,,", "affected_share"), ("A-1,Payments,ai,low,10,2,1,0.25,4,6,major,,3,,x", "found_by"),
                       ("A-1,,ai,low,10,2,1,0.25,4,6,none,,,,", "area"), ("A-1,Payments,ai,low,nan,2,1,0.25,4,6,none,,,,", "review_hours"),
                       ("A-1,Payments,ai,low,10,2,1,0.25,4,6,major,customer,3,magic,x", "cause")):
        with pytest.raises(RecordError, match=f"Line 2: {words}"):
            read_changes(f"{HEAD}\n{bad}")
    with pytest.raises(RecordError, match="Line 3.*already"):
        read_changes(f"{HEAD}\n{good}\n{good}")
    with pytest.raises(RecordError, match="Missing column"):
        read_changes("change,area\n1,2")
    with pytest.raises(RecordError, match="no changes"):
        read_changes(HEAD)
