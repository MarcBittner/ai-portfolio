import pytest
from hand import data, history, rule

from gatereplay.replay import replay


def by_id(out):
    return {r["release"]: r for r in out["releases"]}


def test_a_rerun_is_held_or_excused_by_what_was_known_that_day():
    # Reruns on R6 and R8. On R6 the test had 0 reruns in 5 earlier runs; on R8 it had 1 in 7 (14 %).
    d = data(*history(reruns=(6, 8)))
    assert [r["release"] for r in replay(d, rule())["releases"] if r["held"]] == ["R6", "R8"]
    assert [r["release"] for r in replay(d, rule(reruns="excuse", flicker_percent=14))["releases"] if r["held"]] == ["R6"]
    assert [r["release"] for r in replay(d, rule(reruns="excuse", flicker_percent=15))["releases"] if r["held"]] == ["R6", "R8"]
    assert not any(r["held"] for r in replay(d, rule(reruns="accept"))["releases"])


def test_later_flicker_does_not_excuse_an_earlier_rerun():
    d = data(*history(reruns=(6, 7, 8, 9, 10)))
    out = by_id(replay(d, rule(reruns="excuse", flicker_percent=20)))
    assert out["R6"]["held"]  # 0 of 5 before it, whatever came after
    assert out["R7"]["held"]  # 1 of 6 = 17 %
    assert not out["R8"]["held"]  # 2 of 7 = 29 %


def test_too_little_history_excuses_nothing():
    out = by_id(replay(data(*history(reruns=(1, 2, 3, 4, 5, 6))), rule(reruns="excuse", flicker_percent=20)))
    assert out["R5"]["held"]  # 4 of 4, but only four runs
    assert not out["R6"]["held"]


def test_a_rerun_proven_real_stops_counting_as_flicker_once_the_defect_is_found():
    rel, res = history(reruns=(2, 7, 9))
    found_early = data(rel, res, "E1,R2,Book,2,30,2026-10-05,double booking\n")
    found_late = data(rel, res, "E1,R2,Book,2,30,2026-10-08,double booking\n")
    r = rule(reruns="excuse", flicker_percent=15)
    assert by_id(replay(found_early, r))["R7"]["held"]  # 0 of 6
    assert not by_id(replay(found_late, r))["R7"]["held"]  # still looked like 1 of 6 = 17 % that day


def test_money_and_kinds():
    rel, res = history(reruns=(6, 8))
    d = data(rel, res, "E1,R8,Book,1,50,2026-10-20,wrong clinic\nE2,R9,Book,3,10,2026-10-21,wrong time\n")
    out = replay(d, rule())
    t = out["totals"]
    # Two holds at 6 h = 12. One Sev 1 stopped: 50 + 80. Net 118.
    assert (t["stopped"], t["escapes"], t["holds"], t["good_held"], t["net"]) == (1, 2, 2, 1, 118)
    kinds = {r["release"]: r["kind"] for r in out["releases"]}
    assert (kinds["R6"], kinds["R8"], kinds["R9"], kinds["R1"]) == ("good_held", "stopped", "missed", "clear")


def test_a_hold_for_another_flow_does_not_count_as_stopping_the_defect():
    rel = "release,team,date,flows,state\nR1,Portal,2026-10-01,Sign in|Messages,shipped\n"
    res = "release,test,flow,layer,result\nR1,Login ui,Sign in,ui,failed\nR1,Msg api,Messages,api,passed\n"
    out = replay(data(rel, res, "E1,R1,Messages,2,30,2026-10-09,lost message\n"), rule())
    assert out["totals"]["stopped"] == 0 and out["totals"]["holds"] == 1 and out["totals"]["net"] == -6
    assert out["releases"][0]["kind"] == "held_other"


def test_scope_and_a_flow_the_release_did_not_list():
    rel = "release,team,date,flows,state\nR1,Charting,2026-10-01,Visit note,shipped\n"
    res = "release,test,flow,layer,result\nR1,Note,Visit note,ui,passed\nR1,Ref,Referral,api,failed\n"
    d = data(rel, res, "E1,R1,Referral,2,30,2026-10-09,referral lost\n")
    narrow, wide = replay(d, rule()), replay(d, rule(scope="all"))
    assert not narrow["escapes"][0]["stopped"] and "did not list" in narrow["escapes"][0]["why"]
    assert wide["escapes"][0]["stopped"]


def test_unproven_flows():
    rel = "release,team,date,flows,state\nR1,Lab,2026-10-01,Alert|Proxy,shipped\n"
    res = "release,test,flow,layer,result\nR1,Alert e2e,Alert,e2e,blocked\n"
    d = data(rel, res)
    assert not replay(d, rule())["releases"][0]["held"]
    reasons = replay(d, rule(unproven=True))["releases"][0]["reasons"]
    assert [r["flow"] for r in reasons] == ["Alert", "Proxy"]
    assert "blocked" in reasons[0]["text"] and "no test" in reasons[1]["text"].lower()


def test_an_excused_test_is_no_proof():
    rel, res = history(reruns=(1, 2, 3, 6))
    r = {"reruns": "excuse", "flicker_percent": 20}
    assert not by_id(replay(data(rel, res), rule(**r)))["R6"]["held"]
    assert by_id(replay(data(rel, res), rule(**r, unproven=True)))["R6"]["held"]
    res += "R6,Book api,Book,api,passed\n"
    assert not by_id(replay(data(rel, res), rule(**r, unproven=True)))["R6"]["held"]


@pytest.mark.parametrize("result,path", [("failed", "red"), ("passed on rerun", "rerun"), ("blocked", "not_run"),
                                         ("not run", "not_run"), ("passed", "green"), (None, "no_test")])
def test_how_a_defect_got_past(result, path):
    rel = "release,team,date,flows,state\nR1,Lab,2026-10-01,Alert,shipped\n"
    res = "release,test,flow,layer,result\nR1,Other,Else,api,passed\n"
    if result:
        res += f"R1,Alert e2e,Alert,e2e,{result}\n"
    out = replay(data(rel, res, "E1,R1,Alert,1,30,2026-10-09,late alert\n"), rule())
    assert out["escapes"][0]["path"] == path


def test_a_team_switched_off_holds_nothing_but_is_still_judged():
    rel, res = history(reruns=(8,))
    d = data(rel, res, "E1,R8,Book,2,50,2026-10-20,x\n")
    out = replay(d, rule(teams_off=["Scheduling"]))
    assert out["totals"]["holds"] == 0 and out["totals"]["stopped"] == 0
    assert out["teams"][0]["advice"] == "on" and out["teams"][0]["net"] == 44


def test_team_advice():
    rel, res = history(reruns=(6, 8))
    assert replay(data(rel, res), rule())["teams"][0]["advice"] == "off"
    noisy = data(*history(reruns=range(1, 11)), "E1,R8,Book,3,20,2026-10-20,x\n")
    assert replay(noisy, rule())["teams"][0]["advice"] == "repair"  # 20 h saved, 60 h of holds
    green = data(rel, res, "E1,R9,Book,3,20,2026-10-20,x\n")
    assert replay(green, rule())["teams"][0]["advice"] == "blind"


def test_a_waiting_release_gets_an_answer_and_no_score():
    rel, res = history(reruns=())
    rel += "R11,Scheduling,2026-10-20,Book,waiting\n"
    res += "R11,Book e2e,Book,ui,passed on rerun\n"
    out = replay(data(rel, res), rule(reruns="excuse"))
    assert out["totals"]["releases"] == 10 and out["totals"]["holds"] == 0
    assert out["waiting"][0]["release"] == "R11" and out["waiting"][0]["held"]
    assert "0 of 10" in out["waiting"][0]["reasons"][0]["text"]


def test_a_gate_switched_off_still_shows_what_a_waiting_release_would_get():
    rel, res = history(reruns=())
    rel += "R11,Scheduling,2026-10-20,Book,waiting\n"
    res += "R11,Book e2e,Book,ui,failed\n"
    w = replay(data(rel, res), rule(teams_off=["Scheduling"]))["waiting"][0]
    assert not w["held"] and w["gate_off"] and w["reasons"]


def test_a_planned_repair_changes_no_answer_for_a_waiting_release():
    rel, res = history(reruns=())
    rel += "R11,Scheduling,2026-10-20,Book,waiting\n"
    res += "R11,Book e2e,Book,ui,passed on rerun\n"
    out = replay(data(rel, res), rule(done=["steady_test:Book e2e"]))
    assert out["waiting"][0]["held"] and out["waiting"][0]["rows"][0]["result"] == "rerun"
