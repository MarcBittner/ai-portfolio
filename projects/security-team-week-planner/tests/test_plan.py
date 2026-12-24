"""Small teams whose best plan can be found on paper."""

import itertools
import random

import pytest
from helpers import answer, finding, person, project, review, setup

from weekplan.notes import add_words
from weekplan.plan import make_plan
from weekplan.solver import Option, Slot, lay_out, solve


def gives(plan):
    return {(g["item"], g["give"]) for g in plan["gives"]}


def test_a_week_that_fits_changes_nothing():
    p = make_plan(setup([person()], [project(days=5), finding("F1", 5)]), [])
    assert p["fits"] and p["pinch"] is None and p["gives"] == [] and p["cost"] == 0


def test_the_pinch_names_the_work_the_people_and_the_missing_days():
    # A and B both do appsec: 5 days each by Fri 22 Jan is 20. B is off all of week one, so 15. Work needs 18.
    off = [f"2027-01-{d}" for d in (11, 12, 13, 14, 15)]
    team = [person("A"), person("B", off=off), person("C", ["cloud"])]
    items = [project("P1", 8), project("P2", 6), project("P3", 4), project("P4", 1, needs=["cloud"])]
    pinch = make_plan(setup(team, items), [])["pinch"]
    assert pinch["people"] == ["A", "B"]
    assert pinch["items"] == ["P1", "P2", "P3"]
    assert (pinch["needed"], pinch["available"], pinch["short"]) == (18, 15, 3)
    assert pinch["by"] == "2027-01-22"


def test_the_smallest_project_that_frees_enough_is_paused():
    # 10 days available, 13 asked for. Pausing 3 is enough; pausing 4 or 6 costs more.
    p = make_plan(setup([person()], [project("P1", 6), project("P2", 4), project("P3", 3)]), [])
    assert gives(p) == {("P3", "pause")} and p["cost"] == 3


def test_a_refusal_moves_the_plan_to_the_next_cheapest_way():
    s = setup([person()], [project("P1", 6), project("P2", 4), project("P3", 3)])
    p = make_plan(s, [answer("P3", "pause")])
    assert gives(p) == {("P2", "pause")} and p["cost"] == 4
    p = make_plan(s, [answer("P3", "pause"), answer("P2", "pause")])
    assert gives(p) == {("P1", "pause")} and p["cost"] == 6


def test_the_plan_says_beforehand_what_a_no_would_cost():
    s = setup([person()], [project("P1", 6), project("P2", 4), project("P3", 3)])
    no = make_plan(s, [])["gives"][0]["if_no"]
    assert no["cost_change"] == 1 and no["adds"][0]["item"] == "P2" and no["misses"] == 0


def test_when_every_way_out_is_refused_the_date_is_missed_and_escalated():
    s = setup([person()], [project("P1", 6), project("P2", 5)])
    p = make_plan(s, [answer(i, g) for i in ("P1", "P2") for g in ("pause", "vendor")])
    assert p["gives"] == [] and [b["item"] for b in p["breaches"]] in (["P1"], ["P2"])
    assert p["breaches"][0]["to"]


def test_a_card_data_review_is_never_made_light():
    # Launch Fri 15 Jan with no buffer: the week has 5 days, the two reviews need 4 each.
    kw = {"launch": "2027-01-15", "buffer_days": 0, "launch_fixed": True}
    items = [review("R1", 4, data="card", **kw), review("R2", 4, data="customer", **kw)]
    p = make_plan(setup([person()], items, policy={"vendor_days": 0}), [])
    assert gives(p) == {("R2", "light")}
    items[1]["data"] = "identity"
    p = make_plan(setup([person()], items, policy={"vendor_days": 0}), [])
    assert p["gives"] == [] and len(p["breaches"]) == 1


def test_an_answer_late_but_before_launch_is_cheaper_than_moving_the_launch():
    # Promise is 2 working days (Wed 13 Jan), launch gate is Tue 19 Jan. Two 3-day reviews.
    kw = {"launch": "2027-01-22", "buffer_days": 3, "data": "card"}
    s = setup([person()], [review("R1", 3, **kw), review("R2", 3, **kw)], policy={"review_sla": 2, "vendor_days": 0})
    p = make_plan(s, [])
    assert {g for _, g in gives(p)} == {"late_answer"} and p["cost"] == 2


def test_an_agreed_launch_move_is_kept_and_not_stretched():
    kw = {"launch": "2027-01-15", "buffer_days": 0, "data": "card"}
    s = setup([person()], [review("R1", 5, **kw), review("R2", 5, **kw)], weeks=3, policy={"vendor_days": 0})
    p = make_plan(s, [answer("R2", "move_launch", "agreed")])
    assert gives(p) == {("R2", "move_launch")}
    move = p["gives"][0]
    assert move["agreed"] and move["new_date"] == "2027-01-22"


def test_vendor_needs_a_briefing_first_and_stays_inside_its_budget():
    # The vendor starts on Mon 18 Jan and needs 4 days: 21 Jan. A half-day briefing is done by us before that.
    kw = {"launch": "2027-01-22", "buffer_days": 0, "launch_fixed": True, "data": "card"}
    items = [review("R1", 10, **kw), review("R2", 4, **kw)]
    base = {"vendor_start": "2027-01-18"}
    team = [person("A"), person("B", per_week=0.5)]
    p = make_plan(setup(team, items, policy=base | {"vendor_days": 4}), [])
    assert gives(p) == {("R2", "vendor")}
    assert next(d for d in p["done"] if d["item"] == "R2")["finish"] == "2027-01-21"
    assert p["vendor"] == {"days": 4, "money": 7600, "budget": 4}
    p = make_plan(setup(team, items, policy=base | {"vendor_days": 3}), [])
    assert p["gives"] == [] and len(p["breaches"]) == 1


def test_a_no_to_vendor_money_holds_for_every_item():
    s = setup([person()], [project("P1", 6), project("P2", 5), project("P3", 1)])
    p = make_plan(s, [answer("P1", "vendor"), answer("P1", "pause"), answer("P2", "pause"), answer("P3", "pause")])
    assert p["gives"] == [] and len(p["breaches"]) == 1
    assert "refused" in {r["kind"] for r in p["breaches"][0]["ruled_out"]}


def test_a_fix_that_cannot_land_in_time_is_escalated_even_when_the_team_has_room():
    # P1 found Fri 8 Jan is due Fri 15 Jan. Engineering needs 5 days, so hand-over was due before we start.
    f = finding("F1", 1, severity="high", data="identity", exposure="internet", arrived="2027-01-08", eng_days=5)
    p = make_plan(setup([person()], [f]), [])
    late = p["already_late"][0]
    assert (late["item"], late["due"]) == ("F1", "2027-01-15")
    assert late["lands"] == "2027-01-18" and late["days_late"] == 3 and late["can_extend"] is False


def test_work_nobody_can_do_is_said_plainly():
    p = make_plan(setup([person()], [project("P1", 2, needs=["cloud"], audit="ISO evidence", due="2027-01-22")],
                        policy={"vendor_days": 0}), [])
    assert p["breaches"][0]["reason"] == "nobody"


def test_nobody_is_booked_on_a_day_off_or_above_their_week():
    team = [person("A", per_week=4, off=["2027-01-13"])]
    p = make_plan(setup(team, [project("P1", 7)]), [])
    booked = [d for d in p["days"] if d["person"] == "A"]
    assert all(d["date"] != "2027-01-13" for d in booked)
    assert sum(d["days"] for d in booked) == pytest.approx(7) and max(d["days"] for d in booked) <= 0.8


def test_the_days_can_add_up_and_still_not_fit_one_owner_each():
    # Two people with 5 days, three 3-day jobs: 9 of 10 days, yet one person would need 6.
    team = [person("A"), person("B")]
    items = [project(f"P{n}", 3) for n in (1, 2, 3)]
    p = make_plan(setup(team, items, weeks=1), [])
    assert p["pinch"] is None and p["fits"] is False and p["cost"] == 3


def test_first_come_first_served_is_compared_on_the_same_dates():
    # The old 5-day project goes first, so the review due Wed misses. The plan does the review first.
    items = [project("P1", 5), review("R1", 2, launch="2027-01-13", buffer_days=0)]
    p = make_plan(setup([person()], items), [])
    assert p["as_they_come"] == ["R1"] and p["fits"]


def brute(slots, caps, people, budget):
    """Every combination, each person checked by laying the work out day by day."""
    best = None
    for combo in itertools.product(*[s.options for s in slots]):
        if sum(o.vendor for o in combo) > budget:
            continue
        if lay_out(combo, caps, people) is None:
            continue
        key = (sum(o.breach for o in combo), sum(o.cost for o in combo))
        best = key if best is None or key < best else best
    return best


@pytest.mark.parametrize("seed", range(40))
def test_the_solver_finds_the_same_optimum_as_trying_everything(seed):
    rng = random.Random(seed)
    people = ["A", "B"]
    caps = {p: [rng.choice([0, 5, 8, 10]) for _ in range(6)] for p in people}
    slots = []
    for n in range(4):
        options = [Option("none", None, 0, 0, 5, breach=9)]
        for p in people:
            effort, release = rng.choice([5, 10, 15, 20]), rng.randint(0, 2)
            due = rng.randint(release, 5)
            options.append(Option("base", p, effort, release, due))
            options.append(Option("move_launch", p, effort, release, 5, cost=rng.randint(1, 9)))
            options.append(Option("vendor", p, 5, 0, 3, cost=rng.randint(1, 9), vendor=2))
        slots.append(Slot(f"I{n}", options))
    got = solve(slots, caps, budget=4)
    assert (got.breach, got.cost) == brute(slots, caps, people, 4)
    assert lay_out(got.chosen, caps, people) is not None


def test_the_headline_is_about_the_work_and_not_about_the_answers():
    s = setup([person()], [project("P1", 3)])
    p = make_plan(s, [answer("P1", "pause", "agreed")])
    assert p["fits"] and gives(p) == {("P1", "pause")}


def test_missing_skills_are_not_called_a_scheduling_problem():
    p = add_words(make_plan(setup([person()], [project("P1", 2, needs=["cloud"])]), []))
    assert "Nobody on the team" in p["pinch_text"]


def test_a_vendor_answer_after_the_promise_pays_for_the_late_answer_and_says_so():
    # Promised in 3 working days: Thu 14 Jan. The vendor starts Mon 18 Jan and needs 4 days: Thu 21 Jan, launch Fri 22.
    kw = {"launch": "2027-01-22", "buffer_days": 0, "launch_fixed": True, "data": "card"}
    items = [review("R1", 10, **kw), review("R2", 4, **kw)]
    team = [person("A"), person("B", per_week=0.5)]
    policy = {"vendor_start": "2027-01-18", "vendor_days": 4, "review_sla": 3}
    p = add_words(make_plan(setup(team, items, policy=policy), []))
    vendor = next(g for g in p["gives"] if g["give"] == "vendor")
    assert vendor["cost"] == 4 * 3 + 2
    assert vendor["after_promise"] == "The answer comes Thu 21 Jan. It was promised by Thu 14 Jan."
    assert vendor["after_promise"] in vendor["note"]
    assert p["late_answers"] == ["R1", "R2"]


def test_a_vendor_answer_inside_the_promise_costs_only_the_vendor_days():
    kw = {"launch": "2027-01-22", "buffer_days": 0, "launch_fixed": True, "data": "card"}
    items = [review("R1", 10, **kw), review("R2", 4, **kw)]
    team = [person("A"), person("B", per_week=0.5)]
    p = add_words(make_plan(setup(team, items, policy={"vendor_start": "2027-01-18", "vendor_days": 4}), []))
    vendor = next(g for g in p["gives"] if g["give"] == "vendor")
    assert vendor["cost"] == 12 and vendor["after_promise"] is None and p["late_answers"] == []
