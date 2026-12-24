"""Small practices worked out by hand. One role, one or two people, round numbers."""
import pytest

from signdesk.planner import (
    biggest_first,
    free_hours,
    hire_values,
    margin,
    price_for_floor,
    recommend,
    repairs,
    sign_anyway,
    solve,
)
from signdesk.practice import Practice, Proposal, Role, Running


def role(name="Architect", people=1, hours=30, cost=100, contractor_rate=0, contractor_hours=0):
    return Role(name=name, people=people, hours=hours, cost=cost, contractor_rate=contractor_rate,
                contractor_hours=contractor_hours)


def deal(name, fee, hours, weeks, earliest=1, latest=None, role="Architect", **k):
    return Proposal(name=name, fee=fee, hours={role: hours}, weeks=weeks, earliest=earliest, latest=latest or earliest, **k)


def practice(proposals, roles=None, running=(), floor=30):
    return Practice(roles=roles or [role()], running=list(running), proposals=proposals, margin_floor=floor)


def test_margin_and_price_for_the_floor():
    # 300 hours at $100 cost $30,000. A fee of $40,000 leaves 25%. For 40% the fee must be 30,000 / 0.6 = $50,000.
    d = deal("A", 40_000, 300, 10)
    p = practice([d], floor=40)
    assert margin(p, d) == pytest.approx(0.25)
    assert price_for_floor(p, d) == 50_000
    assert recommend(p).starts == {}
    d.fee = 50_000
    assert recommend(p).starts == {"A": 1}


def test_running_work_takes_its_hours_first():
    p = practice([], running=[Running(name="R", hours={"Architect": 20}, weeks_left=3)])
    assert free_hours(p)["Architect"][:4] == [10, 10, 10, 30]


def test_two_smaller_deals_beat_the_biggest_one():
    # Each needs 30 hours a week for 10 weeks from week 1 or 11. The big one needs 20 weeks: 100,000 against 60,000 + 60,000.
    big = deal("Big", 100_000, 600, 20)
    a, b = deal("A", 60_000, 300, 10), deal("B", 60_000, 300, 10, latest=11)
    p = practice([big, a, b])
    best = recommend(p)
    assert best.starts == {"A": 1, "B": 11} and best.contribution == 120_000 and best.proven
    assert biggest_first(p).starts == {"Big": 1}
    forced = sign_anyway(p, "Big")
    assert forced.starts == {"Big": 1} and forced.contribution == 100_000


def test_a_deal_starts_later_when_that_lets_it_fit():
    p = practice([deal("A", 60_000, 300, 10, latest=6)], running=[Running(name="R", hours={"Architect": 10}, weeks_left=4)])
    assert recommend(p).starts == {"A": 5}


def test_contractors_fill_the_gap_only_when_they_pay_for_themselves():
    # 10 hours a week are missing for 10 weeks: 100 contractor hours.
    roles = [role(contractor_rate=200, contractor_hours=10)]
    d = deal("A", 60_000, 400, 10)
    best = recommend(practice([d], roles, floor=0))
    assert best.starts == {"A": 1} and best.contractor_cost == 20_000 and best.contribution == 40_000
    dear = [role(contractor_rate=700, contractor_hours=10)]
    assert recommend(practice([d], dear, floor=0)).starts == {}
    few = [role(contractor_rate=200, contractor_hours=9)]
    assert recommend(practice([d], few, floor=0)).starts == {}


def test_signing_a_deal_that_cannot_fit_at_all():
    assert sign_anyway(practice([deal("A", 90_000, 310, 10)]), "A") is None


def test_one_more_person_is_worth_the_deals_they_make_possible():
    # A second architect lets both 10-week deals run at once.
    p = practice([deal("A", 60_000, 300, 10), deal("B", 50_000, 300, 10)])
    v = hire_values(p)[0]
    # 26 weeks at 30 hours and $100 cost $78,000.
    assert (v["role"], v["gain"], v["salary"], v["worth_it"]) == ("Architect", 50_000, 78_000, False)
    assert v["signs"] == ["B"]


def test_signed_deals_stay_signed():
    small = deal("Small", 40_000, 300, 10, signed=1)
    big = deal("Big", 90_000, 300, 10)
    assert recommend(practice([small, big])).starts == {"Small": 1}


def test_repairs_when_signed_work_no_longer_fits():
    # Two people, two signed deals side by side. One leaves.
    a, b = deal("A", 60_000, 300, 10, latest=3, signed=1), deal("B", 60_000, 300, 10, latest=3, signed=1)
    whole = practice([a, b], [role(people=2)])
    assert recommend(whole).starts == {"A": 1, "B": 1}
    broken = practice([a, b], [role(people=1, contractor_rate=150)])
    assert recommend(broken) is None
    r = {x["kind"]: x for x in repairs(broken)}
    # One deal waits for the other: 10 weeks later, 8 more than its client agreed to.
    assert r["move"]["weeks"] == 10 and r["move"]["beyond"] == 8 and len(r["move"]["starts"]) == 1
    # Or 30 contractor hours a week for 10 weeks at $150.
    assert r["contractors"]["hours_a_week"] == {"Architect": 30} and r["contractors"]["cost"] == 45_000
    # Or one client is released and its fee is lost.
    assert r["release"]["name"] == "A" and r["release"]["cost"] == 60_000


def test_repair_that_needs_no_client_favour():
    a = deal("A", 60_000, 300, 10, latest=3, signed=1)
    p = practice([a], running=[Running(name="R", hours={"Architect": 30}, weeks_left=2)])
    move = next(r for r in repairs(p) if r["kind"] == "move")
    assert move["starts"] == {"A": 3} and move["beyond"] == 0


def test_the_search_agrees_with_trying_everything():
    import itertools
    import random
    rng = random.Random(7)
    for _ in range(25):
        roles = [role(people=2, contractor_rate=180, contractor_hours=20), role("Engineer", 3, 30, 80, 140, 30)]
        ps = [Proposal(name=f"D{i}", fee=rng.randrange(40, 200) * 1000, weeks=(w := rng.randrange(4, 12)),
                       hours={"Architect": rng.randrange(5, 40) * w, "Engineer": rng.randrange(5, 60) * w},
                       earliest=(e := rng.randrange(1, 6)), latest=e + rng.randrange(0, 3)) for i in range(4)]
        p = practice(ps, roles, floor=0)
        best = 0
        for pick in itertools.product(*[[None, *(range(d.earliest, d.latest + 1) if margin(p, d) >= 0 else [])] for d in ps]):
            got = solve(p, {d.name: s for d, s in zip(ps, pick, strict=True)})
            if got:
                best = max(best, got.contribution)
        assert recommend(p).contribution == pytest.approx(best)


def test_nothing_ends_after_the_plan():
    assert recommend(practice([deal("A", 60_000, 300, 10, earliest=18)])).starts == {}
    assert recommend(practice([deal("A", 60_000, 300, 10, earliest=17)])).starts == {"A": 17}
