"""Schedules worked out by hand. A week has five days and a freeze in week 2 means the end of day 10."""
import numpy as np
import pytest
from plans import item, person, plan

from fabroadmap.changes import apply
from fabroadmap.sample import sample_plan
from fabroadmap.schedule import chances, overruns, simulate, typical


def ends(p):
    return {row["name"]: row["end"] for row in typical(p)["items"]}


def two_on_one():
    return plan([person("A", "Port to C++"), person("B", "Review", "Port to C++")],
                [item("X", ("Port to C++", "A", 4), ("Review", "B", 2)), item("Y", ("Port to C++", "A", 3))])


def test_second_item_waits_until_the_shared_person_is_free():
    # A ports X on days 1-4, B reviews on 5-6. A starts Y on day 5 and ends on day 7.
    assert ends(two_on_one()) == {"X": 6, "Y": 7}
    waits = typical(two_on_one())["waits"]
    assert waits == [{"item": "Y", "person": "A", "days": 4}]


def test_support_days_slow_every_step_of_that_person():
    # Five days less two of support is 0.6 of a day each day: 3 days of work need 5 days.
    p = plan([person("A", "Port to C++", support=2)], [item("X", ("Port to C++", "A", 3))])
    assert ends(p) == {"X": 5}


def test_finishing_on_the_freeze_day_makes_it_and_one_day_later_does_not():
    p = plan([person("A", "Port to C++")], [item("X", ("Port to C++", "A", 10))])
    assert chances(p)["X"] == 1
    p.items[0].steps[0].days = 10.5
    assert chances(p)["X"] == 0


def test_moving_an_item_to_the_top_swaps_who_waits():
    # Y first: days 1-3. X ports on 4-7 and is reviewed on 8-9.
    assert ends(apply(two_on_one(), {"type": "top", "item": "Y"})) == {"Y": 3, "X": 9}


def test_a_paused_item_takes_nobody_and_cannot_make_its_release():
    p = apply(two_on_one(), {"type": "pause", "item": "X"})
    assert ends(p) == {"X": None, "Y": 3}
    assert chances(p) == {"X": 0, "Y": 1}


def test_an_absence_stops_the_step_and_it_goes_on_afterwards():
    # A is away on days 1-3, so X runs on 4-7, its review on 8-9, and Y on 8-10.
    assert ends(apply(two_on_one(), {"type": "away", "person": "A", "days": 3})) == {"X": 9, "Y": 10}


def test_a_step_already_done_is_skipped():
    p = plan([person("A", "Port to C++"), person("B", "Review")],
             [item("X", ("Port to C++", "A", 0), ("Review", "B", 2))])
    assert ends(p) == {"X": 2}


def test_someone_with_no_days_never_finishes():
    p = plan([person("A", "Port to C++", support=5)], [item("X", ("Port to C++", "A", 1))])
    assert ends(p) == {"X": None}
    assert chances(p)["X"] == 0


def test_chance_counts_how_often_past_overruns_would_miss_the_freeze():
    # Half of the past ports took as long as planned, half took twice as long. 6 days become 6 or 12, freeze is day 10.
    past = [("Port to C++", False, 5, 5)] * 5 + [("Port to C++", False, 5, 10)] * 5
    p = plan([person("A", "Port to C++")], [item("X", ("Port to C++", "A", 6))], history=past)
    assert chances(p)["X"] == pytest.approx(0.5, abs=0.07)


def test_the_fast_replay_and_the_plain_one_agree_day_by_day():
    # The plain version is the reference: same rules, written a second time without arrays.
    base = sample_plan()
    for change in (None, {"type": "pause", "item": base.items[-1].name}, {"type": "top", "item": base.items[3].name},
                   {"type": "away", "person": base.people[0].name, "days": 6}):
        p = apply(base, change) if change else base
        factors = np.array([[1.0, 0.7, 1.3, 1.9]] * 400).reshape(20, 20, 4)
        fast = simulate([p], lambda i, s, f=factors[0, 0]: f)[0]
        for r, factor in enumerate(factors[0, 0]):
            slow = typical(p, factor=lambda i, s, f=factor: f)["items"]
            by_name = {row["name"]: row["end"] for row in slow}
            for i, it in enumerate(p.items):
                end = fast[i, r]
                assert (None if np.isnan(end) else int(end)) == by_name[it.name], (it.name, factor)


def test_two_lucky_ai_items_do_not_change_the_pace():
    past = [("Port to C++", False, 5, 6)] * 5 + [("Port to C++", True, 5, 1)] * 4
    p = plan([person("A", "Port to C++")], [item("X", ("Port to C++", "A", 6))], history=past)
    assert set(overruns(p, "Port to C++", True)) == {1.2}
    p.history.append(p.history[-1])
    assert set(overruns(p, "Port to C++", True)) == {0.2}
