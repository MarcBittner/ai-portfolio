import random

from scipy.stats import hypergeom

from instrcheck import facts, stats


def test_bounds_match_scipy():
    for size, n, k in [(420, 150, 0), (420, 150, 12), (180, 100, 79), (57, 20, 20)]:
        lo, hi = stats.bounds(size, n, k, one_in=40)
        plausible = [
            good for good in range(k, size - n + k + 1)
            if hypergeom.sf(k - 1, size, good, n) > 1 / 40
            and hypergeom.cdf(k, size, good, n) > 1 / 40
        ]
        assert (lo, hi) == (plausible[0], plausible[-1])


def test_figures_by_hand():
    # 200 marked, 100 read, 80 matter: 160. 400 rejected, 150 read, 15 matter: 40.
    parts = {"marked": stats.Part(200, 100, 80), "rejected": stats.Part(400, 150, 15),
             "error": stats.Part(0, 0, 0)}
    f = stats.figures(parts)
    assert f.found == 160 / 200
    assert f.wrong == 0.2
    assert f.left == 40
    assert f.found_low < 0.8 < f.found_high


def test_an_answer_the_ai_could_not_give_counts_as_not_found():
    parts = {"marked": stats.Part(200, 100, 80), "rejected": stats.Part(400, 150, 15),
             "error": stats.Part(10, 10, 10)}
    assert stats.figures(parts).found == 160 / 210


def test_part_smaller_than_its_sample_is_read_whole_and_has_no_range():
    parts = {"marked": stats.Part(60, 60, 45), "rejected": stats.Part(90, 90, 9),
             "error": stats.Part(0, 0, 0)}
    f = stats.figures(parts)
    assert (f.found_low, f.found, f.found_high) == (45 / 54,) * 3
    assert (f.left_low, f.left_high, f.unread_left) == (9, 9, 0)


def test_zero_found_missed_is_never_a_bare_zero():
    parts = {"marked": stats.Part(200, 100, 80), "rejected": stats.Part(400, 150, 0),
             "error": stats.Part(0, 0, 0)}
    f = stats.figures(parts)
    assert f.left == 0
    assert f.left_high > 0
    assert f.unread == 250
    assert f.unread_left == f.left_high


def test_range_holds_the_truth_at_least_95_times_in_100():
    truth = {"marked": (200, 150), "rejected": (400, 50), "error": (0, 0)}
    assert stats.coverage(truth, draws=1000, rng=random.Random(3)) >= 950


def test_the_ranges_hold_for_each_wording_against_the_known_truth():
    for row in facts.measured()["per"].values():
        assert row["held"] >= 950
