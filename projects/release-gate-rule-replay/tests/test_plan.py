from hand import data, history, rule

from gatereplay.plan import Costs, best_rule, plan
from gatereplay.replay import replay

COSTS = Costs(days=5, new_test=4, stronger_test=2, steady_test=2, working_env=3)


def two_teams(proxy=20):
    # Scheduling: reruns on R3, R5, R7 are noise. Lab: L1 blocked, a Sev 1 worth 40 h came through.
    rel, res = history(reruns=(3, 5, 7))
    rel += "L1,Lab,2026-10-05,Alert,shipped\nL2,Lab,2026-10-06,Proxy,shipped\n"
    res += "L1,Alert e2e,Alert,e2e,blocked\n"
    return data(rel, res, f"E1,L1,Alert,1,40,2026-10-09,late alert\nE2,L2,Proxy,3,{proxy},2026-10-10,wrong name\n"
                          "E3,R5,Book,2,30,2026-10-11,double booking\n")


def test_the_plan_by_hand():
    # Gate on, nothing repaired: Scheduling 30 - 3x6 = 12, Lab 0. Base 12.
    # steady: R3 and R7 are no longer held: 30 - 6 = 24, gain 12 for 2 days.
    # env: 40 + 80 - 6 = 114 for 3 days. new test: 20 - 6 = 14 for 4 days.
    p = plan(two_teams(), rule(), COSTS)
    assert p["base"] == 12 and p["value"] == 12 + 12 + 114 and p["days_used"] == 5
    assert {(c["kind"], c["gain"]) for c in p["chosen"]} == {("steady_test", 12), ("working_env", 114)}
    assert p["teams_on"] == ["Lab", "Scheduling"]
    assert p["left"][0]["kind"] == "new_test" and p["left"][0]["gain"] == 14
    # With 7 days the new test (14) takes the place of the steadied one (12): 12 + 114 + 14.
    assert p["next_step"] == {"days": 7, "extra_days": 2, "value": 140, "adds": ["new_test:Proxy"],
                              "drops": ["steady_test:Book e2e"]}


def test_fewer_days_take_the_dangerous_one_first():
    p = plan(two_teams(), rule(), COSTS.model_copy(update={"days": 4}))
    assert [c["kind"] for c in p["chosen"]] == ["working_env"]
    assert plan(two_teams(), rule(), COSTS.model_copy(update={"days": 0}))["chosen"] == []


def test_two_small_repairs_can_beat_a_big_one():
    # No extra for Sev 1. env: 40 - 6 = 34 for 4 days. new test: 45 - 6 = 39 and steady: 12, for 2 days each.
    costs = COSTS.model_copy(update={"days": 4, "working_env": 4, "new_test": 2})
    p = plan(two_teams(proxy=45), rule(sev1_hours=0), costs)
    assert {c["kind"] for c in p["chosen"]} == {"new_test", "steady_test"} and p["value"] == 12 + 39 + 12


def test_the_replay_agrees_with_the_plan():
    p = plan(two_teams(), rule(), COSTS)
    out = replay(two_teams(), rule(done=[c["id"] for c in p["chosen"]]))
    assert out["totals"]["net"] == p["value"]


def test_a_repair_the_rule_cannot_use_is_worth_nothing():
    # A steadied test turns the real rerun into a red, and a rule that lets reds through ignores it.
    p = plan(two_teams(), rule(failed=False, reruns="accept"), COSTS)
    assert p["chosen"] == [] and p["value"] == 0


def test_a_team_whose_gate_costs_more_than_it_saves_stays_off():
    d = data(*history(reruns=(2, 4, 6)))
    p = plan(d, rule(), COSTS)
    assert p["teams_on"] == [] and p["chosen"] == [] and p["value"] == 0


def test_best_rule_is_checked_on_weeks_it_has_not_seen():
    rel, res = history(reruns=(1, 2, 3, 6, 9), n=12)
    d = data(rel, res, "E1,R6,Book,2,50,2026-10-20,a\nE2,R12,Book,2,30,2026-10-20,b\n")
    out = best_rule(d, rule())
    assert out["best"]["net"] >= replay(d, rule())["totals"]["net"]
    assert out["check"]["learned_on"] == 8 and out["check"]["checked_on"] == 4
    assert out["check"]["escapes"] == 1 and out["check"]["stopped"] == 0


def test_the_early_weeks_do_not_know_a_defect_found_later():
    # R6 is among the 8 early releases. The 4 later ones start on 9 October.
    rel, res = history(reruns=(6, 9), n=12)
    esc = "E1,R6,Book,2,50,2026-10-{},a\nE2,R9,Book,2,30,2026-10-20,b\n"
    known = best_rule(data(rel, res, esc.format("07")), rule())
    assert known["check"]["stopped"] == 1  # 50 h saved for one hold: the gate is on, and it stops R9 too
    late = best_rule(data(rel, res, esc.format("20")), rule())
    assert late["check"]["stopped"] == 0  # on 9 October nobody knew of E1, so there was no reason for a gate
