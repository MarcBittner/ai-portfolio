import numpy as np

from gaugetrace import practice, score, search


def quiet(n, seed):
    return np.random.default_rng(seed).normal(0, 0.03, n)


def test_a_jump_is_found_on_its_day():
    period = quiet(129, 2)
    period[60:] -= 0.25
    got = search.find(quiet(128, 1), period)
    assert (got.day, got.shape) == (60, "jump")
    assert got.earliest <= 60 <= got.latest


def test_a_check_piece_that_changed_does_not_accuse_the_gauge():
    common = quiet(129, 3)
    common[50:] -= 0.3
    verdict = search.judge(quiet(128, 1), quiet(129, 2), quiet(128, 4), common, clear=10)
    assert verdict.kind == "check_piece_changed"
    assert score.start_for("likely", verdict) is None
    assert score.start_for("earliest", verdict) is None


def test_no_clear_start_falls_back_to_the_last_good_calibration():
    verdict = search.judge(quiet(128, 1), quiet(129, 2), quiet(128, 3), quiet(129, 4), clear=1e9)
    assert verdict.kind == "cannot_tell"
    assert {score.start_for(c, verdict) for c in score.CHOICES} == {0}


def test_practice_sets_are_separate_and_a_third_of_each():
    tune, shown = practice.case_sets()
    assert len(tune) == len(shown) == 100
    for cases in (tune, shown):
        found = [sum(c.kind == k for c in cases) for k in practice.KINDS]
        assert max(found) - min(found) <= 1


def test_what_each_choice_costs_and_misses_on_the_shown_cases():
    table = score.run()["table"]
    for kind in ("jump", "creep"):
        assert table["last_good"][kind]["missed_bad"] == 0  # the most work, the fewest missed
        assert table["last_good"][kind]["good_tested"] > table["earliest"][kind]["good_tested"]
        assert table["earliest"][kind]["good_tested"] > table["likely"][kind]["good_tested"]
        assert table["earliest"][kind]["missed_bad"] <= table["likely"][kind]["missed_bad"]
    # The slow creep goes worst, and it is shown as it is.
    assert table["likely"]["creep"]["missed_bad"] > table["likely"]["jump"]["missed_bad"]
