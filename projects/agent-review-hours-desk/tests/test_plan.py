"""Plans small enough to solve on paper, and one compared with every possible plan."""
import itertools
import random

import pytest

from reviewhours import plan
from reviewhours.plan import make_plan, missing_hours, usual_ways
from reviewhours.rates import Evidence
from reviewhours.tables import Area, Change, Person


class Known(Evidence):
    """Evidence with the share of hidden defects given, so that a plan can be checked on paper."""
    share: dict

    def hidden(self, area):
        return self.share[area]


def ev(**share):
    e = Known()
    e.share = share
    e.full_caught, e.full_missed = 7, 1      # 8 of 10
    e.quick_caught, e.quick_missed = 0, 3    # 1 of 5
    e.full_pace, e.quick_pace = 1.0, 0.25
    return e


def change(id, area="Web", minutes=60, author="ana", agent="pass", release=False):
    return Change(id, id, area, author, agent, minutes, "6.2" if release else "", release)


WEB, LIC = Area("Web", 4, False), Area("Licence", 1, True)


def where(p):
    return {d.change.id: (d.kind, d.person) for d in p.decisions}


def test_low_risk_goes_out_on_the_agents_word_and_high_risk_gets_a_person():
    # 4 days to repair: a 5% share is 0.2 days, under the limit; reviewing for an hour costs 0.125 and saves 0.16.
    e = ev(Web=0.05, Wrap=0.05)
    p = make_plan([change("a"), change("b", "Wrap")], [WEB, Area("Wrap", 20, False)], [Person("bo", ["Web", "Wrap"], 1)], e, 0.4)
    assert where(p) == {"a": ("agent", None), "b": ("person", "bo")}
    # a: 0.2 days. b: one day, of which a full review leaves a fifth.
    assert p.repair_days == pytest.approx(0.2 + 0.2)


def test_spare_hours_go_where_they_save_more_than_they_cost():
    one = Person("bo", ["Web"], 8)
    assert where(make_plan([change("a")], [WEB], [one], ev(Web=0.05), 0.4))["a"][0] == "person"   # saves 0.16, costs 0.125
    assert where(make_plan([change("a")], [WEB], [one], ev(Web=0.03), 0.4))["a"][0] == "agent"    # saves 0.096


def test_nobody_reviews_their_own_change_or_an_area_they_do_not_know():
    p = make_plan([change("a", "Licence", author="bo")], [LIC], [Person("bo", ["Licence"], 9), Person("cy", ["Web"], 9)], ev(Licence=0.01), 1)
    assert where(p)["a"] == ("wait", None)
    assert "bo" in p.decisions[0].why and "own" in p.decisions[0].why


def test_a_flag_and_an_always_area_need_a_person_whatever_the_risk():
    p = make_plan([change("a", "Licence"), change("b", agent="flag")], [WEB, LIC], [], ev(Web=0.0, Licence=0.0), 9)
    assert {k for k, _ in where(p).values()} == {"wait"}


def test_the_release_comes_first_when_hours_are_short():
    e, bo = ev(Licence=0.5), Person("bo", ["Licence"], 2)
    p = make_plan([change("s1", "Licence"), change("s2", "Licence"), change("big", "Licence", 120, release=True)], [LIC], [bo], e, 1)
    assert where(p) == {"s1": ("wait", None), "s2": ("wait", None), "big": ("person", "bo")}


def test_missing_hours_are_the_fewest_that_free_the_release():
    lic = [change("a", "Licence", 90, release=True), change("b", "Licence", 60, release=True), change("c", "Licence", 60)]
    people = [Person("bo", ["Licence"], 1), Person("cy", ["Licence"], 1)]
    # 150 minutes for the release against 60 + 60: one of them needs 30 more. The third change is not asked for.
    assert missing_hours(lic, [LIC], people, ev(Licence=0.5), 1) in (({"bo": 0.5}, True), ({"cy": 0.5}, True))
    assert missing_hours(lic, [LIC], [Person("bo", ["Web"], 9)], ev(Licence=0.5), 1) == (None, True)


def test_missing_hours_that_are_not_proven_to_be_the_fewest_are_not_called_so(monkeypatch):
    solve = plan._solve
    monkeypatch.setattr(plan, "_solve", lambda *a: (solve(*a)[0], False))
    hours, fewest = missing_hours([change("a", "Licence", 90, release=True)], [LIC], [Person("bo", ["Licence"], 1)], ev(Licence=0.5), 1)
    assert hours == {"bo": 0.5} and not fewest


def test_reviewing_everything_at_a_pace_between_the_two_records_catches_a_share_between_them():
    changes = [change("a"), change("b")]
    everything, trust = usual_ways(changes, [WEB], [Person("bo", ["Web"], 0.9)], ev(Web=0.25))
    assert everything["pace"] == pytest.approx(0.45)
    # 0.45 lies 0.2 / 0.75 of the way from the hurried pace to the full one: 0.2 + 0.2667 * 0.6 = 0.36.
    assert everything["repair_days"] == pytest.approx(2 * 0.25 * 4 * (1 - 0.36))
    assert trust["repair_days"] == pytest.approx(2)
    enough, _ = usual_ways(changes, [WEB], [Person("bo", ["Web"], 1)], ev(Web=0.25))
    assert enough["repair_days"] == pytest.approx(2 * (1 - 0.4))


def test_a_little_more_time_never_makes_hurrying_jump():
    e = ev(Web=0.25)
    rates = [e.catch_at(x / 100) for x in range(101)]
    assert rates[0] == pytest.approx(0.2) and rates[-1] == pytest.approx(0.8)
    assert all(0 <= b - a < 0.02 for a, b in zip(rates, rates[1:], strict=False))


def brute(changes, areas, people, e, limit):
    cost = {a.name: a for a in areas}
    best = None
    for pick in itertools.product(["agent", "wait", *range(len(people))], repeat=len(changes)):
        used, held, waits, days = [0] * len(people), 0, 0, 0.0
        for c, k in zip(changes, pick, strict=True):
            risk = e.hidden(c.area) * cost[c.area].repair_days
            if k == "agent":
                if cost[c.area].always or c.agent == "flag" or risk > limit:
                    break
                days += risk
            elif k == "wait":
                if not (cost[c.area].always or c.agent == "flag" or risk > limit):
                    break
                waits, held = waits + 1, held + c.release
            else:
                p = people[k]
                if c.area not in p.areas or p.name == c.author:
                    break
                used[k] += c.minutes
                days += (e.flag_right() * cost[c.area].repair_days if c.agent == "flag" else risk) * 0.2 + c.minutes / 480
        else:
            if all(u <= p.hours * 60 for u, p in zip(used, people, strict=True)):
                score = (held, waits, round(days, 6))
                best = score if best is None or score < best else best
    return best


def test_the_search_finds_what_trying_every_plan_finds():
    rnd = random.Random(3)
    areas = [WEB, LIC, Area("Audio", 12, False)]
    for _ in range(25):
        changes = [change(str(i), rnd.choice(["Web", "Licence", "Audio"]), rnd.choice([30, 60, 90, 120]), rnd.choice(["bo", "cy", "di"]),
                          rnd.choice(["pass", "pass", "pass", "flag"]), rnd.random() < 0.5) for i in range(6)]
        people = [Person("bo", ["Web", "Audio"], rnd.choice([1, 2, 3])), Person("cy", ["Licence", "Web", "Audio"], rnd.choice([1, 2, 3]))]
        e = ev(Web=rnd.choice([0.02, 0.05, 0.2]), Licence=0.1, Audio=rnd.choice([0.01, 0.2]))
        p = make_plan(changes, areas, people, e, 0.4)
        kinds = [d for d in p.decisions if d.kind == "wait"]
        got = (sum(d.change.release for d in kinds), len(kinds), round(p.repair_days + p.review_minutes / 480, 6))
        assert got == pytest.approx(brute(changes, areas, people, e, 0.4), abs=1e-5)
        for q in people:
            assert sum(d.change.minutes for d in p.decisions if d.person == q.name) <= q.hours * 60
