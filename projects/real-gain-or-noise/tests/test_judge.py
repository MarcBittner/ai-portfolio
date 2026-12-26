"""Each expected number here was worked out by hand; the sum stands beside it."""
import pytest

from gaincheck.judge import Checks, Settings, judge, near_copy, paired, share_interval, upper_share, zero_faults_needed
from gaincheck.parse import read_cases, read_runs

HEAD = "approach,case,run,group,outcome,cost,seconds,trace\n"
ALL = Checks(dropped=True, copies=True, groups=True, price=True)
LOOSE = Settings(min_right=0, max_critical=100, max_seconds=1000, wrong_cost=10, volume=1000)


def rows(name, outcomes, per_group=1, cost=0.0, seconds=1.0, run=1, trace=""):
    return "".join(f"{name},c{i},{run},g{i // per_group},{o},{cost},{seconds},{trace}\n" for i, o in enumerate(outcomes))


def run(text, checks=ALL, settings=LOOSE, cases="", **kw):
    return judge(read_runs(HEAD + text), read_cases(cases), settings, checks, **kw)


def one(result, name):
    return next(a for a in result["approaches"] if a["name"] == name)


def test_dropped_runs_are_failures_once_the_check_is_on():
    # 8 right, 2 dropped: the log's own score is 8/8, the honest one 8/10.
    text = rows("agent", ["right"] * 8 + ["dropped"] * 2)
    assert one(run(text, Checks()), "agent")["right"] == 100
    r = run(text, Checks(dropped=True))
    assert one(r, "agent")["right"] == 80
    assert one(r, "agent")["dropped"] == 2


def test_a_run_missing_from_the_log_counts_like_a_dropped_one():
    # rules has 10 cases, agent's log holds only 8 of them.
    text = rows("rules", ["right"] * 10) + rows("agent", ["right"] * 8)
    assert one(run(text, Checks()), "agent")["right"] == 100
    r = one(run(text, Checks(dropped=True)), "agent")
    assert (r["right"], r["dropped"]) == (80, 2)


def test_a_missing_repeat_counts_too():
    # 2 cases x 2 runs expected, one repeat absent: 3 of 4.
    text = rows("agent", ["right", "right"]) + "agent,c0,2,g0,right,0,1,\n"
    assert one(run(text, Checks(dropped=True)), "agent")["right"] == 75


def test_interval_by_group_matches_the_hand_sum():
    # 4 groups of 2 cases with 2, 2, 2, 0 right. Mean .75; residuals .5 .5 .5 -1.5, squares sum to 3;
    # variance 4/3 * 3 / 8^2 = .0625, error .25, t(3) = 3.1824: half width .7956.
    mean, half = share_interval([[1, 1], [1, 1], [1, 1], [0, 0]], 0.05)
    assert mean == .75
    assert half == pytest.approx(.7956, abs=1e-4)


def test_repeating_the_same_runs_does_not_buy_certainty():
    outcomes = ["right", "wrong", "right", "right"] * 5
    once = one(run(rows("a", outcomes, 2)), "a")
    five = one(run("".join(rows("a", outcomes, 2, run=k) for k in range(5))), "a")
    assert (once["low"], once["high"]) == (five["low"], five["high"])
    naive = one(run("".join(rows("a", outcomes, 2, run=k) for k in range(5)), Checks()), "a")
    assert naive["high"] - naive["low"] < five["high"] - five["low"]


def test_zero_critical_mistakes_is_not_proof_of_none():
    # 1 - .025^(1/94) = 3.85%; to rule out 2%: ln .025 / ln .98 = 182.6, so 183 cases.
    assert upper_share(0, 94) == pytest.approx(.0385, abs=1e-4)
    assert zero_faults_needed(0, .02) == 183


def test_perfect_score_still_has_a_lower_end():
    # 12 groups all right: .025^(1/12) = 73.5%.
    a = one(run(rows("a", ["right"] * 12)), "a")
    assert a["right"] == a["high"] == 100
    assert a["low"] == pytest.approx(73.5, abs=.05)


def test_near_copies_are_found_through_changed_numbers_and_dates():
    a = "Hello, invoice 4411 of 3 May for 12 pallets is attached. The rate went up by 40 euro, please pay by Friday."
    b = "Hello, invoice 9027 of 9 June for 8 pallets is attached. The rate went up by 75 euro, please pay by Friday."
    c = "Hello, our bank account changed last week. Please send every open payment to the new one from now on, thanks."
    assert near_copy(a, b) > .7
    assert near_copy(a, c) < .2


def test_copied_cases_leave_the_test_set():
    text = rows("a", ["right"] * 5 + ["wrong"] * 5)
    words = "please pay invoice {} for the forty steel racks we sent to your north depot last week"
    cases = (f"case,used_for,text\nt1,tuning,{words.format(1)}\nc0,test,{words.format(2)}\n"
             "c1,test,A completely different message about a wrong delivery address\n")
    assert one(run(text, Checks(dropped=True), cases=cases), "a")["right"] == 50
    r = run(text, Checks(dropped=True, copies=True), cases=cases)
    assert [p["case"] for p in r["evidence"]["copies"]] == ["c0"]
    assert one(r, "a")["right"] == pytest.approx(100 * 4 / 9, abs=.05)


def test_cost_per_case_adds_running_mistakes_and_upkeep():
    # 10 cases: 8 right, 1 wrong, 1 critical. .5 + 2 * 10/10 + 2000/1000 = 4.5
    text = rows("a", ["right"] * 8 + ["wrong", "critical"], cost=.5)
    a = one(run(text, settings=LOOSE.model_copy(update={"upkeep": {"a": 2000}})), "a")
    assert a["total"] == pytest.approx(4.5)


def test_simpler_approach_stays_until_the_other_is_proven_cheaper():
    # agent is right on 1 more of 20: a lead of 10/20 = .5 per case, from one group only.
    close = rows("rules", ["right"] * 17 + ["wrong"] * 3) + rows("agent", ["right"] * 18 + ["wrong"] * 2)
    r = run(close)
    assert r["advice"]["pick"] == "rules"
    agent = next(c for c in r["advice"]["others"] if c["name"] == "agent")
    # d is -10 in one of 20 groups: mean -.5, variance 20/19*(9.5^2+19*.25)/400 = .25, error .5, t(19) at 95% 2.093 -> 1.0465
    assert (agent["diff"], agent["proven"]) == (-.5, False)
    assert agent["half"] == pytest.approx(1.05, abs=.01)
    # to shrink 1.0465 to .5: 20 * 2.093^2 = 87.6 -> 88 groups, 68 more
    assert agent["more_groups"] == 68
    clear = rows("rules", ["right"] * 8 + ["wrong"] * 12) + rows("agent", ["right"] * 18 + ["wrong"] * 2)
    assert run(clear)["advice"]["pick"] == "agent"


def test_nothing_is_proven_on_fewer_than_ten_groups():
    text = rows("rules", ["wrong"] * 18, 2) + rows("agent", ["right"] * 18, 2)
    r = run(text)
    assert r["advice"]["pick"] == "rules"
    assert "10" in r["advice"]["others"][0]["why"]


def test_price_of_a_mistake_changes_the_pick():
    # agent costs 1 more a case and saves half of all mistakes.
    text = rows("rules", ["right", "wrong"] * 20) + rows("agent", ["right"] * 40, cost=1)
    assert run(text)["advice"]["pick"] == "agent"
    assert run(text, settings=LOOSE.model_copy(update={"wrong_cost": 1}))["advice"]["pick"] == "rules"


def test_bars_shut_out_an_approach_and_can_shut_out_all():
    text = rows("rules", ["right"] * 10 + ["wrong"] * 10) + rows("agent", ["right"] * 20, seconds=50)
    s = LOOSE.model_copy(update={"min_right": 80})
    assert run(text, settings=s)["advice"]["pick"] == "agent"
    r = run(text, settings=s.model_copy(update={"max_seconds": 20}))
    assert (r["advice"]["pick"], r["advice"]["status"]) == (None, "none")


def test_unproven_critical_limit_means_pilot_not_build():
    text = rows("a", ["right"] * 30)
    r = run(text, settings=LOOSE.model_copy(update={"max_critical": 2}))
    assert r["advice"]["status"] == "pilot"
    assert r["advice"]["clean_cases_needed"] == 153  # 183 in all, 30 are there
    assert run(text, settings=LOOSE.model_copy(update={"max_critical": 20}))["advice"]["status"] == "build"


def test_without_the_price_check_the_highest_score_wins():
    text = rows("rules", ["right"] * 17 + ["wrong"] * 3) + rows("agent", ["right"] * 18 + ["wrong"] * 2)
    assert run(text, Checks())["advice"]["pick"] == "agent"


def test_cause_is_the_first_step_that_went_wrong_and_can_be_tried_as_fixed():
    slow, plain = "read=ok>lookup=timeout>decide=skipped", "read=ok>lookup=ok>decide=ok"
    text = (rows("rules", ["right"] * 10 + ["wrong"] * 20)
            + rows("agent", ["right"] * 10, trace="read=ok>lookup=ok>decide=ok")
            + "".join(f"agent,c{i},1,g{i},{'dropped' if i < 20 else 'wrong'},0,60,{slow if i < 20 else plain}\n"
                      for i in range(10, 30)))
    r = run(text)
    causes = {c["cause"]: c["runs"] for c in one(r, "agent")["causes"]}
    assert causes == {"lookup: timeout": 10, "every step ok, answer wrong": 10}
    fixed = run(text, fix=("agent", "lookup: timeout"))
    assert one(fixed, "agent")["right"] == pytest.approx(66.7, abs=.05)
    assert (r["advice"]["pick"], fixed["advice"]["pick"]) == ("rules", "agent")


def test_paired_difference_ignores_what_both_get_wrong():
    a, b = {"x": 10.0, "y": 0.0, "z": 10.0}, {"x": 10.0, "y": 0.0, "z": 0.0}
    d = paired(a, b, {"x": "g1", "y": "g2", "z": "g3"}, .05)
    assert d.diff == pytest.approx(10 / 3)
    assert d.groups == 3


def test_one_critical_mistake_does_not_shield_a_worse_approach():
    # rules: 8 wrong and 1 critical in 40, agent: all right. The limit, not the price, deals with the critical one.
    text = rows("rules", ["right"] * 31 + ["wrong"] * 8 + ["critical"]) + rows("agent", ["right"] * 40)
    assert run(text)["advice"]["pick"] == "agent"
    assert run(text, settings=LOOSE.model_copy(update={"max_critical": 1}))["advice"]["others"][0]["kind"] == "bar"
