"""The 300 made-up portfolios. The README quotes these figures, so they are held here."""

import pytest

from paidoff.score import score


@pytest.fixture(scope="module")
def got():
    return score()


def test_the_page_tells_the_board_a_figure_close_to_the_truth(got):
    for level in got.values():
        assert abs(level["this page"]["over"]) < 0.15e6
        assert level["this page"]["over"] < level["with against without"]["over"] < level["before against after"]["over"]


def test_the_correction_does_not_pick_better_and_the_readme_says_so(got):
    for level in got.values():
        assert level["this page"]["true"] <= level["with against without"]["true"]
        assert level["correction alone"]["true"] <= level["with against without"]["true"] + 0.01e6
