"""The advice, on plans small enough to know the right answer without a computer."""
import itertools

import pytest
from plans import item, person, plan

from fabroadmap.advice import advise, ai_by_item, expected_loss, losses, shortlist
from fabroadmap.changes import Refused, apply, possible
from fabroadmap.sample import sample_plan

HISTORY = ([("Port to C++", False, 10, 10)] * 6 + [("Port to C++", True, 10, 6)] * 6
           + [("Review", False, 2, 2)] * 6 + [("Review", True, 2, 5)] * 6)


def test_it_stops_the_cheap_item_that_blocks_the_dear_one():
    # One person, 10 days to the freeze, 8 days for each item. Only one fits; the cheap one is on top.
    p = plan([person("A", "Port to C++")], [item("Cheap", ("Port to C++", "A", 8), cost=20),
                                            item("Dear", ("Port to C++", "A", 8), cost=300)])
    # Dear ends on day 16: it misses day 10 and makes day 20, so it costs half.
    assert expected_loss(p) == 150
    got = advise(p, 1)
    assert got["after"] == 10  # Cheap is now the late one
    assert got["steps"][0]["change"] == {"type": "top", "item": "Dear"}


def test_it_stops_an_item_when_the_order_alone_does_not_help():
    # The review of Dear waits for the person who ports Cheap.
    p = plan([person("A", "Port to C++"), person("B", "Review", "Port to C++", support=2.5)],
             [item("Cheap", ("Port to C++", "B", 4), cost=20), item("Dear", ("Port to C++", "A", 8), ("Review", "B", 1), cost=300)])
    # Cheap takes B until day 8, Dear is written on day 8 and reviewed on 9-10. A longer Cheap blocks it.
    assert expected_loss(p) == 0
    p.items[0].steps[0].days = 6
    p.items[0].release = 2
    assert expected_loss(p) == 150  # B is free on day 13
    assert advise(p, 1)["after"] == 0


def test_one_release_late_costs_a_share_and_never_shipping_costs_all():
    people = [person("A", "Port to C++")]
    late = plan(people, [item("X", ("Port to C++", "A", 12), cost=200)], late=0.25)
    assert expected_loss(late) == 50
    assert expected_loss(apply(late, {"type": "pause", "item": "X"})) == 200


def test_a_protected_item_changes_the_advice():
    p = plan([person("A", "Port to C++"), person("B", "Port to C++")],
             [item("Next", ("Port to C++", "A", 8), cost=20, keep=True), item("Dear", ("Port to C++", "A", 8), cost=300)])
    assert all(s["change"]["type"] != "pause" for s in advise(p, 3)["steps"])


def test_no_change_is_advised_when_all_make_it():
    p = plan([person("A", "Port to C++")], [item("X", ("Port to C++", "A", 3))])
    got = advise(p, 3)
    assert got["steps"] == [] and got["after"] == 0


def test_ai_helps_where_writing_is_the_queue():
    # By hand 14 + 2 days: day 16, the freeze is day 15. With AI 8.4 days of writing and 5 of review by someone idle: day 14.
    people = [person("Writer", "Port to C++"), person("Reviewer", "Review")]
    p = plan(people, [item("X", ("Port to C++", "Writer", 14), ("Review", "Reviewer", 2))], freezes=(3, 4), history=HISTORY)
    row = ai_by_item(p)[0]
    assert row["gain"] == 50  # by hand day 16: one release late
    assert row["saved"] == pytest.approx(5.6) and row["added"] == pytest.approx(3)


def test_ai_hurts_where_the_reviewer_is_the_queue():
    people = [person("Writer", "Port to C++"), person("Reviewer", "Review", "Port to C++")]
    p = plan(people, [item("X", ("Port to C++", "Writer", 5), ("Review", "Reviewer", 2)),
                      item("Z", ("Port to C++", "Reviewer", 11), cost=80)], freezes=(3, 4), history=HISTORY)
    # By hand the reviewer does Z on 1-5, X on 6-7, Z on 8-13. AI: Z on 1-3, X on 4-8, Z on 9-16: misses day 15.
    assert expected_loss(p) == 0
    assert ai_by_item(p)[0]["gain"] == -40


def test_ai_is_not_advised_without_enough_finished_work():
    p = plan([person("Writer", "Port to C++"), person("Reviewer", "Review")],
             [item("X", ("Port to C++", "Writer", 14), ("Review", "Reviewer", 2))], freezes=(3, 4),
             history=HISTORY[:6] + HISTORY[6:10] + HISTORY[12:])
    assert ai_by_item(p)[0]["measured"] is False
    assert all(s["change"]["type"] != "ai" for s in advise(p, 3)["steps"])


def test_every_advised_step_earns_its_place():
    p = sample_plan()
    got = advise(p, 4)
    changes = [s["change"] for s in got["steps"]]
    for left_out in changes:
        q = p
        try:
            for c in changes:
                if c is not left_out:
                    q = apply(q, c)
        except Refused:
            continue
        assert expected_loss(q) > got["after"]


def test_two_steps_are_as_good_as_trying_every_pair():
    p = sample_plan()
    best = expected_loss(p)
    singles = possible(p)
    pairs = []
    for a, b in itertools.combinations(singles, 2):
        try:
            pairs.append(apply(apply(p, a), b))
        except Refused:
            continue
    best = min(best, *losses(pairs))
    assert advise(p, 2)["after"] <= best * 1.1


def test_the_same_plan_gets_the_same_advice_twice():
    assert advise(sample_plan(), 3) == advise(sample_plan(), 3)


def test_a_large_roadmap_tries_a_bounded_number_of_changes():
    people = [person(f"p{n}", "Port to C++", "Review", "Support", support=1) for n in range(20)]
    items = [item(f"i{n}", ("Port to C++", f"p{n % 5}", 9), ("Review", f"p{5 + n % 3}", 3), cost=n + 1, release=2)
             for n in range(20)]
    p = plan(people, items, freezes=(10, 12))
    assert len(possible(p)) > 400
    tried = shortlist(p)
    assert len(tried) == 40 and {c["type"] for c in tried} == {"hand", "support", "pause", "top"}
