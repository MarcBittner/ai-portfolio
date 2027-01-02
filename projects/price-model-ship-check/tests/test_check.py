"""The hard rule: a new version ships only if the data shows that no kind of car got worse."""

import pytest

from shipcheck.check import decide_release, decide_row

# (mean difference in points of the price, its standard error, cars)
CLEAR = (-0.6, 0.15, 700)
WORSE = (1.4, 0.2, 700)
UNSURE = (0.3, 0.3, 500)


@pytest.mark.parametrize("stats,word", [(CLEAR, "no worse"), (WORSE, "worse"), (UNSURE, "too few to tell")])
def test_each_word(stats, word):
    assert decide_row(*stats)["word"] == word


def test_better_by_chance_alone_is_not_no_worse():
    # The estimate is better, but the unfavorable end of the range reaches past half a point.
    assert decide_row(-0.1, 0.4, 400)["word"] == "too few to tell"


def test_eight_looks_need_the_stricter_limit_to_say_worse():
    assert decide_row(0.6, 0.25, 500)["word"] == "too few to tell"  # above 1.96 standard errors, below 2.73


def test_too_few_says_how_many_more():
    assert decide_row(*UNSURE)["more"] > 0


def test_ship_needs_a_better_average_and_all_eight():
    assert decide_release(CLEAR, [CLEAR] * 8)["ship"]
    assert not decide_release(CLEAR, [CLEAR] * 7 + [UNSURE])["ship"]
    assert not decide_release(CLEAR, [CLEAR] * 7 + [WORSE])["ship"]
    assert not decide_release((0.0, 0.1, 5000), [CLEAR] * 8)["ship"]
