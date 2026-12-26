"""Cases worked out by hand on a very small pharmacy: one team, one or two steps, no growth."""
from itertools import permutations

import pytest

from launchload.engine import WEEKS, plan, score, search, simulate
from launchload.model import Scenario


def scenario(items, *, steps=None, teams=None, volume=1000, growth=0, reserve=0, untested=100, late_cost=1):
    return Scenario.model_validate({
        "start": "2027-01-04", "weekly_volume": volume, "growth_pct": growth, "reserve_pct": reserve,
        "untested_pct": untested, "late_cost": late_cost,
        "steps": steps or [{"id": "check", "name": "Check", "limit": 1500, "share_pct": 100}],
        "teams": teams or [{"id": "t", "name": "Team", "engineers": 10, "upkeep_pct": 0}],
        "items": items})


def launch(id="L", weeks=10, volume=1000, promised="2027-01-11", **kw):
    return {"id": id, "name": f"Launch {id}", "kind": "launch", "effort": {"t": weeks}, "max_people": 10,
            "test_weeks": 0, "volume": volume, "ramp_weeks": 1, "margin": 1, "delay_cost": 0,
            "due": promised, "shares": {"check": 100}, **kw}


def fix(id="F", weeks=20, gain=1000, **kw):
    return {"id": id, "name": f"Fix {id}", "kind": "fix", "effort": {"t": weeks}, "max_people": 10,
            "test_weeks": 0, "step": "check", "gain": gain, **kw}


def test_teams_work_down_the_list_and_upkeep_takes_its_part():
    # 10 engineers, 50% upkeep = 5 a week. A (10) takes weeks 0-1, B (5) week 2, plus one test week.
    s = scenario([fix("A", 10), fix("B", 5, test_weeks=1)],
                 teams=[{"id": "t", "name": "Team", "engineers": 10, "upkeep_pct": 50}])
    r = simulate(s, ["A", "B"], hold=True)
    assert r["ready"] == {"A": 2, "B": 4}


def test_no_more_people_than_an_item_can_use():
    # A can use 4 of 10, so B gets the other 6 in the same week.
    s = scenario([fix("A", 8, max_people=4), fix("B", 6)])
    assert simulate(s, ["A", "B"], hold=True)["ready"] == {"A": 2, "B": 1}


def test_work_waits_for_what_it_depends_on():
    s = scenario([fix("B", 10, after=["A"]), fix("A", 10, test_weeks=2)])
    # A is built after week 0 and usable from week 3; B then takes week 3.
    assert simulate(s, ["B", "A"], hold=True)["ready"] == {"A": 3, "B": 4}


def test_a_fix_that_cuts_upkeep_gives_the_team_back_its_time():
    s = scenario([fix("A", 5, gain=0, step=None, upkeep_team="t", upkeep_cut=50), fix("B", 10)],
                 teams=[{"id": "t", "name": "Team", "engineers": 10, "upkeep_pct": 50}])
    # Week 0: A done. Upkeep 0 from week 1: B's 10 fit in that one week.
    assert simulate(s, ["A", "B"], hold=True)["ready"] == {"A": 1, "B": 2}


def test_todays_plan_overloads_and_counts_each_late_prescription_once():
    # 2,000 arrive from week 1 against a limit of 1,500 until the fix lands in week 3 (limit 2,500).
    # Week 1: 500 wait. Week 2: 1,000 wait. Week 3: 500 left. Week 4: 0.
    # First come first served, late = min(arrivals, waiting) = 500 + 1,000 + 500.
    s = scenario([launch(), fix()])
    r = simulate(s, ["L", "F"], hold=False)
    assert r["live"]["L"] == 1 and r["ready"]["F"] == 3
    assert r["waiting"][:5] == [0, 500, 1000, 500, 0]
    assert r["late"] == 2000


def test_held_launch_waits_for_the_fix_and_nobody_is_late():
    s = scenario([launch(), fix()])
    r = simulate(s, ["L", "F"], hold=True)
    assert r["live"]["L"] == 3 and r["late"] == 0
    # Fix first is no quicker: it lands in week 2, the launch is built in week 3.
    assert simulate(s, ["F", "L"], hold=True)["live"]["L"] == 3


def test_reserve_is_kept_free():
    # 2,000 on 2,500 is 80%: a 20% reserve lets it through, 21% does not.
    items = [launch(), fix()]
    assert simulate(scenario(items, reserve=20), ["L", "F"], hold=True)["live"]["L"] == 3
    assert simulate(scenario(items, reserve=21), ["L", "F"], hold=True)["live"]["L"] is None


def test_untested_gain_counts_in_part_and_the_test_result_replaces_it():
    items = lambda **kw: [launch(), fix(**kw)]
    # Needs 500 more. 50% of 1,000 untested is just enough, 49% is not; a test result of 40% is not either.
    assert simulate(scenario(items(), untested=50), ["L", "F"], hold=True)["live"]["L"] == 3
    assert simulate(scenario(items(), untested=49), ["L", "F"], hold=True)["live"]["L"] is None
    assert simulate(scenario(items(tested_pct=40)), ["L", "F"], hold=True)["live"]["L"] is None


def test_growth_later_in_the_half_also_blocks_a_launch():
    # Base grows 1% a week: 1,000 * 1.01^25 = 1,282. With 300 more that is over 1,500 at the end only.
    s = scenario([launch(volume=300)], growth=1)
    assert simulate(s, ["L"], hold=True)["live"]["L"] is None
    assert simulate(scenario([launch(volume=200)], growth=1), ["L"], hold=True)["live"]["L"] == 1


def test_a_launch_cannot_slip_through_on_a_ramp_the_plan_does_not_finish():
    # Room for 500 of 1,000, a 10-week ramp. A start in week 21 reaches only 500 by week 25,
    # but its full volume never fits, so no start is allowed.
    s = scenario([launch(ramp_weeks=10)])
    assert simulate(s, ["L"], hold=True)["live"]["L"] is None
    # The next launch in the list may not take room that a ramp still needs: 300 of 500 are spoken for.
    s = scenario([launch("A", 1, 300, ramp_weeks=26), launch("B", 1, 250)])
    assert simulate(s, ["A", "B"], hold=True)["live"] == {"A": 1, "B": None}


def test_only_prescriptions_that_need_a_step_wait_there():
    steps = [{"id": "check", "name": "Check", "limit": 5000, "share_pct": 100},
             {"id": "claim", "name": "Claim", "limit": 700, "share_pct": 50}]
    # Base 1,000 brings 500 claims, the launch 1,000 brings 900: 1,400 on 700 is 200%, so 700 claims wait.
    # The 600 prescriptions without a claim are not late.
    s = scenario([launch(shares={"check": 100, "claim": 90})], steps=steps)
    r = simulate(s, ["L"], hold=False)
    assert r["load"][1][1] == pytest.approx(2.0)
    assert r["waiting"][1] == pytest.approx(700)
    # Week 2 adds 700 more, all 1,400 of that week's claims are late.
    assert r["waiting"][2] == pytest.approx(1400)


def test_first_launch_in_the_list_gets_the_room():
    items = [launch("A", 1, 400), launch("B", 1, 400)]
    assert simulate(scenario(items), ["A", "B"], hold=True)["live"] == {"A": 1, "B": None}
    assert simulate(scenario(items), ["B", "A"], hold=True)["live"] == {"A": None, "B": 1}


def test_small_start_is_the_largest_share_that_fits():
    # Room for 500 of 1,000 until the fix lands: the offer is 50% from week 1, all of it from week 3.
    s = scenario([launch(delay_cost=100), fix()])
    r = simulate(s, ["L", "F"], hold=True)
    assert r["offer"]["L"] == 50 and r["delay_cost"] == 200
    s.items[0].small_start = True
    r = simulate(s, ["L", "F"], hold=True)
    assert r["first"]["L"] == 1 and r["live"]["L"] == 3 and r["late"] == 0
    assert r["delay_cost"] == 100  # two weeks late for half of the volume
    assert r["margin"] == 500 * 2 + 1000 * (WEEKS - 3)


def test_legal_date_missed_is_counted_in_weeks():
    must = {"id": "M", "name": "Legal", "kind": "legal", "effort": {"t": 10}, "max_people": 10, "test_weeks": 0,
            "due": "2027-01-11"}
    s = scenario([fix("F", 20), must])
    assert simulate(s, ["F", "M"], hold=True)["legal_weeks"] == 2
    assert simulate(s, ["M", "F"], hold=True)["legal_weeks"] == 0


def test_score_puts_the_law_first_then_patients_then_money():
    law = {"legal_weeks": 1, "late": 0, "net": 9e9}
    late = {"legal_weeks": 0, "late": 10, "net": 9e9}
    poor = {"legal_weeks": 0, "late": 0, "net": -5}
    assert score(poor) < score(late) < score(law)


def test_search_matches_trying_every_order():
    items = [launch("A", 10, 900, delay_cost=400), launch("B", 5, 500, "2027-01-18", delay_cost=900),
             fix("F", 20, 700), fix("G", 10, 500),
             {"id": "M", "name": "Legal", "kind": "legal", "effort": {"t": 10}, "max_people": 10, "test_weeks": 0,
              "due": "2027-02-01"}]
    s = scenario(items, volume=1000)
    ids = [i["id"] for i in items]
    best = min(score(simulate(s, list(o), hold=True)) for o in permutations(ids))
    order, tried = search(s)
    assert score(simulate(s, order, hold=True)) == best
    assert best < score(simulate(s, ids, hold=True))
    assert tried <= 1500


def test_plan_says_why_a_launch_is_held_and_what_frees_it():
    s = scenario([launch(), fix()])
    out = plan(s, ["L", "F"], hold=True)["plan"]
    row = out["launches"][0]
    assert row["verdict"] == "Hold"
    assert "Check at 133.3% of its limit in the week of 11 Jan" in row["why"]
    assert "Fix F" in row["why"]


def test_plan_names_the_fix_it_leans_on_and_the_work_that_can_wait():
    s = scenario([launch(), fix("F", tested_pct=60), fix("X", 10, gain=0, step=None, upkeep_team="t", upkeep_cut=0)])
    out = plan(s, ["L", "F", "X"], hold=True)["plan"]
    lean = out["leans_on"][0]
    assert lean["id"] == "F" and lean["moves"] == [{"name": "Launch L", "before": "25 Jan",
                                                    "after": "not this half"}]
    assert [w["id"] for w in out["can_wait"]] == ["X"]


def test_nothing_that_can_wait_changes_the_result_when_all_of_it_is_dropped():
    s = scenario([launch(), fix("F"), fix("G", 20)])
    out = plan(s, ["L", "F", "G"], hold=True)["plan"]
    gone = {w["id"] for w in out["can_wait"]}
    # Either fix alone is enough, so only one of them may be called unneeded.
    assert gone == {"G"}
    rest = s.model_copy(update={"items": [i for i in s.items if i.id not in gone]})
    assert score(simulate(rest, ["L", "F"], hold=True)) == score(simulate(s, ["L", "F", "G"], hold=True))


def test_a_small_start_that_never_becomes_full_is_named_as_one():
    s = scenario([launch(small_start=True), fix(gain=100)])
    row = plan(s, ["L", "F"], hold=True)["plan"]["launches"][0]
    # Room for 500 of 1,000 at first and for 600 with the fix, which comes later: 50% fits from the first week.
    assert (row["verdict"], row["state"], row["live"]) == ("Small start", "50% from 11 Jan", None)
    assert "50%" in row["why"]


def test_todays_list_says_how_much_of_the_overload_each_launch_brings():
    # 1,000 + 100 + 600 = 1,700 on 1,500. A brings 100/1,500 = 6.7 points, B 600/1,500 = 40.
    s = scenario([launch("A", 1, 100), launch("B", 1, 600)])
    a, b = plan(s, ["A", "B"], hold=False)["today"]["launches"]
    assert a["verdict"] == b["verdict"] == "Overload"
    assert "peaks at 113.3% in the week of 11 Jan" in a["why"] and "6.7 points" in a["why"]
    assert "40.0 points" in b["why"]
