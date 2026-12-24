import random
from itertools import combinations

import pytest
from helpers import sample

from phipath.fixes import DEFAULT_COSTS, SHARED, clearing_sets
from phipath.model import parse_design
from phipath.plan import Project, make_plan
from phipath.sample import SAMPLE_WEEKS, sample_designs


def projects(**choice):
    return [Project(id=str(i), design=(d := parse_design(t)), choice=choice.get(d.name.split()[0], "plan"))
            for i, t in enumerate(sample_designs(), 1)]


def names(plan, state="go"):
    return sorted(r["name"].split()[0] for r in plan["projects"] if r["decision"] == state)


def test_fourteen_weeks_worked_by_hand():
    # Gateway 4 to build + 1.5 second country. Visit 0.5; Benefits 0.5 + own index 2.5; Canada 0.5;
    # Referral on its own 2.5 + 2. Total 5.5 + 0.5 + 3 + 0.5 + 4.5 = 14.
    p = make_plan(projects(), 14)
    assert p["build"] == ["gateway", "second_country"]
    assert names(p) == ["Benefits", "Referral", "Staff", "Triage", "Visit"]
    assert (p["hours"], p["weeks_used"]) == (95 + 60 + 55 + 70 + 30, 14)
    # Each team alone: Visit 3 + Benefits 5.5 + Referral 4.5 = 13.
    assert (p["alone"]["hours"], p["alone"]["weeks_used"]) == (95 + 60 + 70 + 30, 13)
    assert SAMPLE_WEEKS == 14


def test_with_few_weeks_building_once_stops_paying():
    # Alone: Visit 3 + Referral 4.5 = 7.5, hours 95 + 70 + 30. The gateway in two countries takes 5.5 first and
    # leaves room for Visit 0.5 and Canada 0.5: 180.
    p = make_plan(projects(), 7.5)
    assert p["build"] == [] and names(p) == ["Referral", "Staff", "Visit"]
    assert (p["hours"], p["weeks_used"]) == (195, 7.5)


def test_no_weeks_still_lets_the_clean_design_go():
    p = make_plan(projects(), 0)
    assert names(p) == ["Staff"] and p["hours"] == 30


def test_what_building_once_saves_is_shown_for_the_same_projects():
    g = next(b for b in make_plan(projects(), 14)["controls"] if b["id"] == "gateway")
    assert g["built"] and g["weeks_once"] == 4 + 3 * 0.5
    assert sorted(u.split()[0] for u in g["users"]) == ["Benefits", "Triage", "Visit"]
    assert g["weeks_alone"] == 3 + 3 and [u.split()[0] for u in g["only_way_for"]] == ["Triage"]


def test_a_shared_part_is_charged_its_own_weeks_only():
    # 1.5 to build and nothing per project. The half week Triage notes needs for the gateway belongs to the gateway.
    c = next(b for b in make_plan(projects(), 14)["controls"] if b["id"] == "second_country")
    assert c["built"] and c["weeks_once"] == 1.5


def test_must_go_live_pushes_others_out_and_says_what_it_costs():
    p = make_plan(projects(Care="must"), 14)
    # Now the sign-in and sign-off parts are shared by two: 3 + 2.5 to build, Care 3 + 1, Referral 1, Visit 3 = 13.5.
    assert p["build"] == ["sign_in", "sign_off"]
    assert names(p) == ["Care", "Referral", "Staff", "Visit"] and (p["hours"], p["weeks_used"]) == (280, 13.5)
    assert p["musts_cost_hours"] == 310 - p["hours"]


def test_musts_that_do_not_fit_are_refused_with_the_shortfall():
    # Alone the care gap agent needs 3 + 2.5 + 2 = 7.5.
    p = make_plan(projects(Care="must"), 5)
    assert not p["feasible"] and p["musts_need_weeks"] == 7.5
    assert names(p) == []


def test_hold_is_respected_even_for_a_clean_design():
    p = make_plan(projects(Staff="hold"), 14)
    assert names(p, "hold") == ["Staff"] and p["hours"] == 280


def test_the_next_step_up_is_the_first_week_count_that_returns_more():
    p = make_plan(projects(), 14)
    n = p["more"]
    assert make_plan(projects(), n["weeks"])["hours"] == n["hours"] > p["hours"]
    assert make_plan(projects(), n["weeks"] - 0.5)["hours"] == p["hours"]


def brute(ps, weeks, costs):
    best = (-1, 0)
    sets = [clearing_sets(p.design) for p in ps]
    for n in range(len(SHARED) + 1):
        for s in combinations(SHARED, n):
            build = sum(costs[k]["build"] for k in s)
            cheap = [min((sum(costs[f]["adopt"] for f in c) for c in cs if {f for f in c if f in SHARED} <= set(s)),
                         default=None) for cs in sets]
            for m in range(2 ** len(ps)):
                live = [i for i in range(len(ps)) if m >> i & 1]
                if any(cheap[i] is None for i in live):
                    continue
                w = build + sum(cheap[i] for i in live)
                if w <= weeks:
                    best = max(best, (sum(ps[i].design.hours_returned_per_week for i in live), -w))
    return best


@pytest.mark.parametrize("seed", range(6))
def test_the_plan_is_the_best_of_every_combination(seed):
    r = random.Random(seed)
    costs = {k: {**v, "build": r.randint(0, 10) / 2, "adopt": r.randint(0, 8) / 2} for k, v in DEFAULT_COSTS.items()}
    ps = projects()
    for p in ps:
        p.design.hours_returned_per_week = r.randint(1, 99)
    for weeks in (0, 3.5, 9, 17):
        p = make_plan(ps, weeks, costs)
        assert (p["hours"], -p["weeks_used"]) == brute(ps, weeks, costs)


def test_care_gap_agent_needs_the_supplier_agreement_in_every_way_out():
    assert all("own_agreement" in c for c in clearing_sets(sample("Care gap outreach agent")))
