"""The hard rule: a planner in the replay knows what the team could know on that day, and nothing more."""

import datetime as dt
import random
from dataclasses import replace

import numpy as np
import pytest

from replay import bench
from replay.agents import Claim, briefing, check, decide, evidence, review_by_rule
from replay.campaign import BadInput, Campaign, Note, Objective, Run, samples
from replay.known import look
from replay.optimizer import Surrogate, expected_improvement, pick


def tiny(results, notes=(), target=30.0):
    """One run a day, four a week. Setting a is the number of the run, setting b is always 0 or 1."""
    runs = tuple(Run(f"T{i}", i // 4 + 1, (float(i), float(i % 2)), r) for i, r in enumerate(results))
    return Campaign("tiny", "Tiny", dt.date(2026, 1, 5), ("a", "b"), runs, Objective(target), tuple(notes))


def note(published, low=0, high=3, id="P1"):
    return Note(id, "A paper", dt.date.fromisoformat(published), "a", low, high, "Low is good.")


def claim(low, high, cites=("m01",), factor="a"):
    return Claim(factor, low, high, "why", list(cites), "model")


def test_a_paper_counts_from_the_day_after_it_came_out():
    c = tiny([1.0] * 12, [note("2026-01-11"), note("2026-01-12", id="P2")])
    known = look(c, [c.weeks[0]])  # planning week 2, on 12 January
    assert [n.id for n in known.notes] == ["P1"]
    assert [n.id for n in known.withheld] == ["P2"]
    assert [n.id for n in look(c, [c.weeks[0]], guard=False).notes] == ["P1", "P2"]


def test_results_that_are_not_measured_cannot_change_a_plan():
    """Turn all hidden results upside down: the next week stays the same."""
    c = samples()["front"]
    weeks = c.weeks[:2]
    hidden = {i for w in c.weeks[2:] for i in w}
    other = replace(c, runs=tuple(replace(r, result=99 - r.result, kept=1.0) if r.id in hidden and r.result else r for r in c.runs))

    def plan(x):
        known = look(x, weeks)
        claims, _ = decide(known, set(), None, use_model=False)
        return claims, bench.choose(known, 6, claims)

    assert plan(c) == plan(other)


def test_the_order_and_the_names_of_open_runs_tell_nothing():
    c = samples()["front"]
    done = {i for i in c.weeks[0]}
    rest = [r for r in c.runs if r.id not in done]
    random.Random(3).shuffle(rest)
    mixed = replace(c, runs=(*[r for r in c.runs if r.id in done], *(replace(r, id=f"X{n}") for n, r in enumerate(rest))))
    a, b = (bench.choose(look(x, [c.weeks[0]]), 6, []) for x in (c, mixed))
    assert a == b


def test_the_model_is_told_no_hidden_run_and_no_team_run_number():
    c = samples()["front"]
    text = briefing(look(c, c.weeks[:2]), set())
    assert text.count("\nm") == 12 and "m13" not in text
    assert not any(r.id in text for r in c.runs)
    assert "R1" not in text and "final report" not in text
    assert str(len(c.runs)) not in text.split("Runs:")[0]


@pytest.mark.parametrize(("c", "code"), [
    (claim(0, 5, ["m09"]), "NOT_KNOWN_YET"),
    (claim(0, 5, ["m01", "R9"]), "FROM_THE_FUTURE"),
    (claim(0, 5, []), "NO_EVIDENCE"),
    (claim(0, 5, factor="c"), "NO_SUCH_SETTING"),
    (claim(5, 4), "BAD_RANGE"),
    (claim(float("nan"), 4), "BAD_RANGE"),
    (claim(0, 3), "NOTHING_THERE"),
    (claim(0, 40), "SAYS_NOTHING"),
])
def test_a_claim_that_cannot_stand_is_dropped(c, code):
    camp = tiny([1.0] * 16, [note("2026-06-01", id="R9")])
    assert check(look(camp, camp.weeks[:1]), c).code == code


def test_own_results_by_hand():
    # Inside a 0..3: 20, 22, 20, 22, mean 21, variance 4/3. Outside: 26, 28, 26, 28, mean 27.
    # Standard error = sqrt(4/3/4 + 4/3/4) = 0.8165, so t = -6 / 0.8165 = -7.35.
    c = tiny([20, 22, 20, 22, 26, 28, 26, 28, 1, 1, 1, 1])
    known = look(c, c.weeks[:2])
    found = evidence(known, claim(0, 3))
    assert (found["inside"], found["outside"]) == (21, 27) and found["t"] == pytest.approx(-7.348, abs=0.001)
    assert review_by_rule(known, claim(4, 11)).code == "SUPPORTED"
    assert evidence(known, claim(0, 2)) is None


def test_our_own_results_beat_a_paper():
    results = [20, 22, 20, 22, 26, 28, 26, 28] + [1.0] * 8
    c = tiny(results, [note("2025-01-01", 0, 3)])
    c = replace(c, runs=(*c.runs, Run("T99", 5, (2.5, 0.0), 1.0)))
    before, after = (next(x for x in decide(look(c, c.weeks[:n]), set(), None, use_model=False)[0] if x.by == "note") for n in (1, 2))
    assert (before.verdict, before.code) == ("keep", "UNTESTED")
    assert (after.verdict, after.code) == ("drop", "AGAINST_OUR_DATA")
    again = decide(look(c, c.weeks[:2]), {after.key}, None, use_model=False)[0]
    assert after.key not in [x.key for x in again]


def test_a_claim_steers_early_and_hardly_later():
    c = tiny([1.0] * 40)
    kept = claim(4, 7)
    kept.verdict = "keep"
    early, late = (bench.steering(look(c, c.weeks[:n]), [kept]) for n in (1, 8))
    assert early[0] == 1 and early[-1] == pytest.approx(0.05**2)
    assert late.min() == pytest.approx(0.05 ** (4 / 9))


def test_two_of_eight_runs_ignore_a_wrong_claim():
    c = samples()["buffer"]
    known = look(c, c.weeks[:5])
    wrong = Claim("growth_c", 110, 125, "w", ["P5"], "note", "keep")
    rows = bench.choose(known, 8, [wrong])
    assert [r["open"] for r in rows] == [False] * 6 + [True] * 2


def test_expected_improvement_by_hand():
    # mean equal to the best: sd / sqrt(2 pi). Certain gain of 1: 1.
    assert expected_improvement(np.array([5.0]), np.array([2.0]), 5.0)[0] == pytest.approx(0.79788, abs=1e-5)
    assert expected_improvement(np.array([6.0]), np.array([1e-6]), 5.0)[0] == pytest.approx(1.0)


def test_the_surrogate_follows_the_data():
    x = np.linspace(0, 1, 12)[:, None]
    model = Surrogate(x, 10 + np.sin(5 * x[:, 0]))
    mean, sd = model.predict(np.array([[0.5], [3.0]]))
    assert mean[0] == pytest.approx(10 + np.sin(2.5), abs=0.1)
    assert sd[1] > 5 * sd[0]


def test_the_limit_after_heat_moves_the_choice():
    x = np.linspace(0, 1, 11)[:, None]
    result, kept = 20 + 8 * x[:, 0], 100 - 30 * x[:, 0]
    seen, left = np.arange(0, 11, 2), np.arange(1, 11, 2)
    free = pick(x[seen], result[seen], None, None, x[left], 1)[0]["at"]
    held = pick(x[seen], result[seen], kept[seen], 90, x[left], 1)[0]["at"]
    assert x[left][free, 0] == pytest.approx(0.9) and x[left][held, 0] == pytest.approx(0.3)


@pytest.mark.parametrize("name", list(samples()))
@pytest.mark.parametrize("agents", [True, False])
def test_a_replay_uses_every_run_at_most_once_and_stops_at_the_target(name, agents):
    c = samples()[name]
    weeks = bench.replay(c, c.weeks[0], agents)
    flat = [i for w in weeks for i in w]
    assert len(flat) == len(set(flat)) and bench.reached(c, weeks) == len(weeks)


def test_chance_by_hand():
    # Four open runs, two a week, one of them a hit: it comes in week 2 or 3, each with probability one half.
    def camp(*rest):
        runs = [Run(f"T{i}", i // 2 + 1, (float(i), 0.0), r) for i, r in enumerate([1, 1, *rest])]
        return Campaign("t", "T", dt.date(2026, 1, 5), ("a", "b"), tuple(runs), Objective(30))
    assert bench.by_chance(camp(1, 1, 31, 1), ["T0", "T1"]) == 2.5
    # Two hits: only 1 of the 6 pairs of places leaves week 2 empty.
    assert bench.by_chance(camp(31, 1, 31, 1), ["T0", "T1"]) == pytest.approx(2 + 1 / 6)
    assert bench.by_chance(camp(1, 1, 1, 1), ["T0", "T1"]) is None
    assert bench.by_chance(camp(1, 1, 31, 1), ["T4"]) == 1


def test_two_of_six_runs_ignore_the_claims():
    c = samples()["front"]
    known = look(c, c.weeks[:1])
    claims, _ = decide(known, set(), None, use_model=False)
    assert [p["open"] for p in bench.choose(known, 6, claims)] == [False] * 4 + [True] * 2


def test_a_failed_device_costs_a_slot_and_ends_nothing():
    c = tiny([20, 21, 22, None, None, 31, None, 23, 24, 25, 26, 27])
    assert not c.objective.reached(c.by_id["T3"])
    weeks = bench.replay(c, c.weeks[0], True)
    assert bench.reached(c, weeks) == len(weeks)


def test_out_of_reach_ends_when_the_runs_are_used_up():
    c = tiny([20.0] * 13, target=99)
    weeks = bench.replay(c, c.weeks[0], True)
    assert sum(map(len, weeks)) == 13 and bench.reached(c, weeks) is None


def test_a_made_up_replay_is_refused():
    c = samples()["front"]
    for weeks in ([["T01", "T01"]], [["T999"]]):
        with pytest.raises(BadInput):
            look(c, weeks)
