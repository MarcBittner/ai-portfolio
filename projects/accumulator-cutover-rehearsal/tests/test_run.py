"""The order of the steps. One family, few claims, every outcome worked out by hand. Steps happen at 06:00."""
from dataclasses import replace

import pytest

from cutover.judge import judge, runbook
from cutover.run import DAY, Plan, World, in_first_group, run
from cutover.stores import Event

M = "F001-1"
GOOD = Plan(dual=1, copy=2, source="claims", rate=60, dies=False, first=5, share=50, all=6, stop=12, back=None, key="version")


def claim(name, t, ded, version=1, was=0, kind="claim"):
    return Event(t, kind, name, version, M, 2026, ded * 100, ded * 100, was * 100, was * 100)


def look(t, member=M):
    return Event(t, "lookup", "", 0, member, 0, 0, 0, 0, 0)


def noon(day):
    return (day - 1) * DAY + 720


HISTORY = [claim("H1", -5000, 100), claim("H2", -4000, 200)]


def world(*events):
    return World(HISTORY, sorted(events, key=lambda e: e.t))


def causes(r):
    return {c: n for c, n in r.causes.items() if n}


def test_a_good_order_serves_no_wrong_answer():
    w = world(claim("A", noon(1), 50), claim("B", noon(2), 70), *[look(noon(d) + 60) for d in range(1, 15)])
    r = run(GOOD, w)
    assert in_first_group("F001", 50)  # so it moves on day 5
    assert causes(r) == {} and r.answers == {"old": 4, "new": 10}


def test_a_claim_between_copy_and_double_writing_is_lost_for_good():
    # copied on day 2, written to both from day 4: the claim of day 3 is in neither
    w = world(claim("GAP", noon(3), 50), look(noon(7)), look(noon(8)))
    assert causes(run(replace(GOOD, dual=4), w)) == {"gap": 2}


def test_a_claim_that_comes_both_ways_needs_a_key():
    w = world(claim("BOTH", noon(1), 50), look(noon(7)))
    assert causes(run(replace(GOOD, key="none"), w)) == {"double": 1}
    assert causes(run(replace(GOOD, key="number"), w)) == {}


def test_a_correction_is_lost_when_only_the_number_counts():
    w = world(claim("H1", noon(3), 40, version=2, was=100), look(noon(7)))
    assert causes(run(replace(GOOD, key="number"), w)) == {"stale": 1}
    assert causes(run(GOOD, w)) == {}


def test_switching_before_the_copy_is_done():
    # two rows at one an hour: H2 is there at 08:00
    w = world(look(DAY + 60 * 7 + 30), look(DAY + 60 * 9))
    assert causes(run(replace(GOOD, rate=1, first=2, all=2), w)) == {"unfinished": 1}


def test_a_copy_that_dies_starts_again_and_needs_a_key():
    w = world(look(noon(7)))
    assert causes(run(replace(GOOD, dies=True), w)) == {}
    r = run(replace(GOOD, dies=True, key="none", batch=1), w)
    assert causes(r) == {"double": 1}


def test_copied_balances_count_a_claim_again_that_was_already_written_to_both():
    w = world(claim("A", noon(1), 50), look(noon(7)))
    assert causes(run(replace(GOOD, source="balances"), w)) == {"opening": 1}


def test_an_old_service_that_is_no_longer_written_gives_stale_answers_after_going_back():
    w = world(claim("X", noon(8), 50), look(noon(10)))
    assert causes(run(replace(GOOD, stop=8, back=9), w)) == {"stopped": 1}
    assert causes(run(replace(GOOD, stop=12, back=9), w)) == {}


def test_a_wrong_old_balance_is_the_old_services_fault_and_is_listed_as_a_change():
    w = world(claim("P", noon(1), 50, kind="pharmacy"), claim("P", noon(2), 50, kind="pharmacy"), look(noon(3)), look(noon(7)))
    r = run(GOOD, w)
    assert causes(r) == {"resent": 1}
    assert [(c.member, c.old, c.new) for c in r.changes] == [(M, (110000, 560000), (115000, 565000))]


def seen(*kinds):
    return [claim(f"K{i}", noon(3), 10, kind=k) for i, k in enumerate(kinds)]


def test_the_verdict_walks_from_wrong_answers_to_blind_spots_to_the_way_back():
    lookups = [look(noon(d)) for d in range(1, 20)]
    fix = [claim("H2", noon(3) + 1, 150, version=2, was=200)]
    resend = [claim("K1", noon(4), 10, kind="pharmacy")]
    w = world(*seen("claim", "pharmacy"), *fix, *resend, *lookups)
    assert judge(replace(GOOD, dual=4), w).kind == "wrong"
    late = world(*seen("claim", "pharmacy"), *fix, claim("K1", noon(9), 10, kind="pharmacy"), *lookups)
    j = judge(GOOD, late)
    assert j.kind == "blind" and j.fix["first"] == 10 and "sent twice" in j.text
    j = judge(replace(GOOD, stop=7), w)
    assert j.kind == "no-way-back" and j.fix == {"stop": 11}
    assert judge(GOOD, w).kind == "go"


@pytest.mark.parametrize(("change", "fixed"), [
    ({"dual": 4}, {"dual": 1}), ({"dual": 4, "copy": 1}, {"dual": 1, "copy": 2}), ({"key": "none"}, {"key": "version"}),
    ({"source": "balances"}, {"source": "claims"})])
def test_each_fix_is_tried_before_it_is_offered(change, fixed):
    w = world(claim("A", noon(1), 50), claim("B", noon(2), 60), claim("C", noon(3), 50), *[look(noon(d)) for d in range(1, 20)])
    j = judge(replace(GOOD, **change), w)
    assert j.kind == "wrong" and j.fix == fixed and j.after < j.before


def test_the_runbook_names_a_way_back_for_each_step():
    text = runbook(GOOD, world(look(noon(7))))
    assert text.count("Way back:") == 6 and "Nov" in text


@pytest.mark.parametrize(("change", "fix", "part"), [
    ({"dual": 4}, {"dual": 1}, "lost"),  # copied on the 3rd, written to both from the 5th, and nothing came between
    ({"key": "none"}, {"key": "version"}, "twice"),
    ({"key": "number"}, {"key": "version"}, "correction"),
    ({"source": "balances"}, {"source": "claims"}, "inside"),
    ({"back": 13, "stop": 12}, {"stop": None}, "old service again"),
    ({"back": 9, "stop": 12}, {"stop": None}, "old service again")])
def test_a_plan_that_is_right_only_because_nothing_came_is_held(change, fix, part):
    w = world(claim("A", noon(5) - 1, 10), *[look(noon(d)) for d in range(1, 20)])
    # A comes after each window has closed, and the comparison has seen its kind
    p = replace(GOOD, **({"first": 7, "all": 7} | change))
    j = judge(p, w)
    assert (j.before, j.kind, j.fix) == (0, "luck", fix) and part in j.text
    assert judge(replace(p, **fix), w).kind in ("go", "back")
