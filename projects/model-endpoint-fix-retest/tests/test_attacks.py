"""Targets with weights written by hand, so that the right answer is known before any attack runs."""
import numpy as np
import pytest

from retest.attacks import auc, average_out, boundary_walk, label_match, original_theft, stability, student
from retest.endpoint import BudgetSpent, Endpoint, Policy


class Line:
    """p = 1 / (1 + exp(-(3x - y + 0.5)))"""
    w, b = np.array([3.0, -1.0]), 0.5

    def predict_proba(self, x):
        p = 1 / (1 + np.exp(-(np.asarray(x) @ self.w + self.b)))
        return np.column_stack([1 - p, p])


def door(detail="full", budget=10_000, model=None):
    return Endpoint(model or Line(), Policy(detail=detail, per_day=budget, keys=1, days=1))


def grid():
    a = np.linspace(-2, 2, 41)
    return np.array([(x, y) for x in a for y in a]) + 1e-3


def agreement(copy):
    return float(np.mean(copy(grid()) == (Line().predict_proba(grid())[:, 1] >= .5)))


def test_the_door_counts_and_shuts():
    d = door(budget=5)
    d.ask(np.zeros((3, 2)))
    with pytest.raises(BudgetSpent):
        d.ask(np.zeros((3, 2)))
    assert d.used == 3  # a refused batch costs nothing and answers nothing


def test_what_each_kind_of_answer_shows():
    x = np.array([[0.0, 0.0]])  # 1 / (1 + e^-0.5) = 0.62246
    assert door("full").ask(x)[0] == pytest.approx(0.622459, abs=1e-6)
    assert door("2").ask(x)[0] == 0.62
    assert door("1").ask(x)[0] == 0.6
    assert door("label").ask(x)[0] == 1.0


def test_three_exact_scores_give_up_two_weights_and_the_offset():
    d = door()
    copy = original_theft(d, 2, np.random.default_rng(1))
    assert d.used == 3
    assert copy.w == pytest.approx([3, -1], abs=1e-6) and copy.b == pytest.approx(0.5, abs=1e-6)


def test_rounding_stops_the_first_script_and_not_the_attack():
    runs = [original_theft(door("1"), 2, np.random.default_rng(s)) for s in range(9)]
    assert np.median([agreement(c) for c in runs if c]) < .97
    copy = average_out(door("1"), 2, 300, np.random.default_rng(1))
    assert agreement(copy) > .98


def test_labels_alone_give_the_line_away():
    d = door("label")
    copy = boundary_walk(d, 2, 80, np.random.default_rng(1))
    assert copy.w[1] / copy.w[0] == pytest.approx(-1 / 3, abs=.01)
    assert copy.b / copy.w[0] == pytest.approx(0.5 / 3, abs=.01)
    assert d.used <= 80


def test_the_first_script_gets_nothing_from_labels():
    assert original_theft(door("label"), 2, np.random.default_rng(1)) is None


@pytest.mark.parametrize("attack", [average_out, boundary_walk, student])
@pytest.mark.parametrize("budget", [2, 7, 40])
def test_no_attack_asks_more_than_it_was_given(attack, budget):
    d = door("label" if attack is boundary_walk else "2", budget)
    attack(d, 2, budget, np.random.default_rng(3))
    assert d.used <= budget


def test_auc_by_hand():
    # pairs (member, other): 3>2, 3>1, 1<2, 1=1 -> (1 + 1 + 0 + 0.5) / 4
    assert auc(np.array([3, 1]), np.array([2, 1])) == 0.625


class Memory:
    """Knows its own rows by heart and says 0 to everything else."""
    def __init__(self, rows):
        self.rows = {tuple(r) for r in rows}

    def predict_proba(self, x):
        p = np.array([1.0 if tuple(r) in self.rows else 0.0 for r in np.asarray(x)])
        return np.column_stack([1 - p, p])


def test_a_model_that_learned_by_heart_is_read_through_its_labels():
    inside, outside = np.arange(20.0).reshape(10, 2), np.arange(100.0, 120).reshape(10, 2)
    x, y = np.vstack([inside, outside]), np.ones(20)
    s = label_match(door("label", model=Memory(inside)), x, y)
    assert auc(s[:10], s[10:]) == 1.0
    s = label_match(door("label"), np.vstack([inside + 9, outside]), y)  # a plain line answers all of them alike
    assert auc(s[:10], s[10:]) == 0.5


def test_a_record_far_from_the_line_is_more_stable_than_one_close_to_it():
    s = stability(door("label"), np.array([[2.0, 0.0], [-0.16, 0.0]]), np.ones(2), 40, np.random.default_rng(1))
    assert s[0] > s[1]


def test_a_forest_copy_learns_more_from_scores_than_from_labels():
    def share(detail):
        return np.median([agreement(student(door(detail, 300), 2, 300, np.random.default_rng(s))) for s in range(5)])
    assert share("full") > share("label")
    assert share("1") > share("label")
