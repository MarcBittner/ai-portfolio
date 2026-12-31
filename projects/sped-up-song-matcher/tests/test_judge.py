import pytest

from songmatch.judge import bar_from_checks, grid, verdict


def test_right_name_above_the_bar_is_recognised():
    assert verdict({"named": 3, "score": 0.9}, own=3, bar=0.5) == "right"


def test_wrong_name_above_the_bar_is_wrong():
    assert verdict({"named": 4, "score": 0.9}, own=3, bar=0.5) == "wrong"


@pytest.mark.parametrize("score", [0.5, 0.1, 0.0])
def test_nothing_is_named_unless_the_score_is_over_the_bar(score):
    assert verdict({"named": 3, "score": score}, own=3, bar=0.5) == "none"


def test_bar_lets_one_wrong_name_in_a_hundred_through():
    best_wrong_scores = [i / 1000 for i in range(1000)]
    bar = bar_from_checks(best_wrong_scores)
    assert sum(s > bar for s in best_wrong_scores) == 10


def test_bar_needs_checks():
    with pytest.raises(ValueError):
        bar_from_checks([])


def test_grid_counts_only_right_names():
    clips = [
        {"piece": 1, "speed": 100, "key": 0, "m": {"named": 1, "score": 0.9}},
        {"piece": 2, "speed": 100, "key": 0, "m": {"named": 1, "score": 0.9}},
        {"piece": 3, "speed": 100, "key": 0, "m": {"named": 3, "score": 0.2}},
        {"piece": 1, "speed": 105, "key": 0, "m": {"named": 1, "score": 0.9}},
    ]
    assert grid(clips, "m", bar=0.5) == {(100, 0): (1, 3), (105, 0): (1, 1)}
