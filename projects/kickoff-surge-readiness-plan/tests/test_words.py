"""The sentences on the page must be true for the night they talk about."""
from dataclasses import replace

from worlds import svc, world

from surge.main import SAMPLE
from surge.model import Wave
from surge.plan import apply_all, make_plan
from surge.read import read
from surge.simulate import simulate
from surge.words import brief, plan_rows, service_row, verdict


def rows(w, turnout=1.0):
    night = simulate(w, turnout)
    return [service_row(w, night, s, turnout) for s in w.services]


def test_skipping_a_change_is_told_for_the_expected_night():
    w = read(SAMPLE)
    plan = make_plan(w, 1.0, 0)
    told = {c["id"]: c["skipped"] for c in plan_rows(w, plan, 0)[0]}
    without = apply_all(w, [c for c in plan.changes if c.id != "pool:ticket-checkout"])
    longer = simulate(without)["gate-scan"].bad_minutes - simulate(plan.world)["gate-scan"].bad_minutes
    assert longer > 30
    assert told["pool:ticket-checkout"] == f"gate-scan fails {longer:.0f} minutes longer."
    # Without this one a quarter of a minute is lost on the expected night: not worth calling a minute.
    assert told["max:ticket-checkout"].startswith("Nothing on the expected night.")


def test_a_change_that_only_serves_the_headroom_says_so():
    w = world(svc(min=15, max=15), headroom=0.2)  # 15 pods carry the expected 1,500 and not 20% more
    plan = make_plan(w)
    text = plan_rows(w, plan, 0)[0][0]["skipped"]
    assert text.startswith("Nothing on the expected night. With 20% more people, shop fails ")


def test_a_scheduled_minimum_claims_no_ramp_length():
    w = world(svc(min=2, max=40, ready_s=240, signal="tickets", per_pod=2), nodes=(1, 100),
              waves=(Wave(19 * 60, "", 1, 0, 1500),))
    c = next(c for c in plan_rows(w, make_plan(w), 0)[0] if c["kind"] == "prewarm")
    assert "15 minutes" not in c["why"]


def test_a_cap_for_a_shared_database_names_connections():
    a = svc("scan", min=2, max=20, db="t", pool=10, pool_needed=10, per_pod=100)
    b = svc("shop", min=10, max=20, db="t", pool=10, pool_needed=10, per_pod=100, priority=500)
    w = world(a, b, dbs=[("t", 200, 200)])
    c = next(c for c in plan_rows(w, make_plan(w), 0)[0] if c["kind"] == "cap")
    assert "database connections" in c["why"]


def test_the_verdict_counts_the_services_it_does_not_name():
    w = world(*(svc(n, min=2, max=2) for n in "abcde"))
    v = verdict(w, rows(w))
    assert len(v["points"]) == 4 and v["points"][-1] == "2 more services go past their error budget."


def test_a_failure_that_starts_at_midnight_has_a_time():
    w = world(svc(min=2, max=2), waves=(Wave(0, "", 1, 150_000, 0),))
    night = simulate(w)
    night["shop"].first_bad = 0.0
    assert service_row(w, night, w.services[0], 1.0)["first"] == "12:00 am"


def test_the_note_names_a_turnout_that_is_not_the_expected_one():
    w = world(svc(min=20))
    d = {"verdict": verdict(w, rows(w)), "cost": 1, "cost_per_game": 1, "holds_to": 100}
    assert "120% of the expected turnout" in brief(w, w, d, d, [], [], 120).splitlines()[0]
    assert "%" not in brief(replace(w), w, d, d, [], [], 100).splitlines()[0]
