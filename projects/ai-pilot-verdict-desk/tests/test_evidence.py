"""Cases worked out by hand, then two simulations that count how often the desk is wrong."""
import random

import pytest

from pilotdesk.evidence import quality, reads_per_arm, reviewers_needed, time_saved
from pilotdesk.log import Case


def cases(reviewer, kind, arm, minutes, n, rework=0.0, group="Adults", read=None):
    return [Case("p", f"{reviewer}{kind}{arm}{group}{i}", kind, group, reviewer, arm, minutes, rework, read)
            for i in range(n)]


def test_easier_cases_make_a_pilot_look_eleven_times_better():
    rows = []
    for r in "abcd":
        rows += cases(r, "easy", "usual", 20, 3) + cases(r, "hard", "usual", 60, 9)
        rows += cases(r, "easy", "ai", 18, 9) + cases(r, "hard", "ai", 58, 3)
    t = time_saved(rows)
    # Usual (3x20 + 9x60)/12 = 50. With AI (9x18 + 3x58)/12 = 28. Every pair of like cases differs by 2.
    assert t["reported"] == pytest.approx(22)
    assert t["same_kind"] == pytest.approx(2) and t["fair"] == pytest.approx(2)


def test_faster_volunteers_are_taken_out_by_comparing_each_reviewer_with_themselves():
    rows = []
    for r, speed in (("fast1", 20), ("fast2", 20), ("slow1", 40), ("slow2", 40)):
        ai, usual = (9, 3) if speed == 20 else (3, 9)
        rows += cases(r, "k", "ai", speed - 1, ai) + cases(r, "k", "usual", speed, usual)
    t = time_saved(rows)
    # Usual (6x20 + 18x40)/24 = 35. With AI (18x19 + 6x39)/24 = 24. Each reviewer saves 1.
    assert t["reported"] == pytest.approx(11) and t["same_kind"] == pytest.approx(11)
    assert t["fair"] == pytest.approx(1)


def test_rework_counts_against_the_saving():
    rows = []
    for r in "abcd":
        rows += cases(r, "k", "usual", 50, 4, rework=2) + cases(r, "k", "ai", 30, 4, rework=25)
    t = time_saved(rows)
    assert t["reported"] == pytest.approx(20) and t["with_rework"] == pytest.approx(-3)


def test_the_range_comes_from_how_much_reviewers_differ():
    rows = []
    for i, r in enumerate("abcd", 1):
        rows += cases(r, "k", "usual", 30, 3) + cases(r, "k", "ai", 30 - i, 3)
    t = time_saved(rows)
    # Savings 1, 2, 3, 4: mean 2.5, sd 1.29099, se 0.645497, t(0.95, 3) = 2.353363.
    assert t["fair"] == pytest.approx(2.5)
    assert t["lo"] == pytest.approx(2.5 - 1.519089, abs=1e-5) and t["hi"] == pytest.approx(2.5 + 1.519089, abs=1e-5)


def test_no_overlap_means_no_fair_comparison():
    rows = [c for r in "abcd" for c in cases(r, "k", "ai", 10, 20)]
    rows += [c for r in "efgh" for c in cases(r, "k", "usual", 30, 20)]
    t = time_saved(rows)
    assert t["reported"] == pytest.approx(20) and t["fair"] is None and t["coverage"] == 0


def reads(kind, arm, n, wrong, group="Adults"):
    return (cases("r", kind, arm, 10, wrong, group=group, read="wrong")
            + cases("q", kind, arm, 10, n - wrong, group=group, read="right"))


def test_wrong_results_are_compared_within_the_same_kind_of_case():
    rows = reads("x", "ai", 100, 10) + reads("x", "usual", 50, 2) + reads("y", "ai", 50, 10) + reads("y", "usual", 100, 20)
    q = quality(rows, margin=0.04)
    # 10% against 4% and 20% against 20%, equal weights: 3 points. Pooled it would look like AI does better.
    assert q["diff"] == pytest.approx(0.03)
    assert q["hi"] == pytest.approx(0.10087, abs=2e-4)
    assert q["ai_wrong"] / q["ai_reads"] < q["usual_wrong"] / q["usual_reads"]
    assert q["status"] == "unsure"


def test_no_errors_in_a_handful_of_reads_is_not_proof():
    assert quality(reads("x", "ai", 5, 0) + reads("x", "usual", 5, 0), 0.04)["status"] == "unsure"
    assert quality(reads("x", "ai", 600, 12) + reads("x", "usual", 600, 12), 0.04)["status"] == "within"
    assert quality(reads("x", "ai", 200, 30) + reads("x", "usual", 200, 8), 0.04)["status"] == "worse"
    assert quality(cases("a", "x", "ai", 9, 50), 0.04)["status"] == "unsure"


def test_how_much_more_evidence_is_needed():
    # 2 x 0.04 x 0.96 x ((1.6449 + 0.8416) / 0.04)^2 = 296.8
    assert reads_per_arm(0.04, 0.04) == 297
    assert reviewers_needed(saving=1.0, break_even=2.0, sd=1.0, now=8) is None
    # At 8 reviewers: (1.8946 + 0.8960) x 2 / sqrt(8) = 1.973, just under a gap of 2. At 7 it is 2.153.
    assert reviewers_needed(saving=4.0, break_even=2.0, sd=2.0, now=5) == 8


def test_a_pilot_that_only_breaks_even_is_rarely_called_a_payer():
    rng, wrong, runs = random.Random(7), 0, 400
    for _ in range(runs):
        rows = []
        for r in "abcdefgh":
            own = rng.gauss(3, 2)
            for i in range(24):
                arm = "ai" if i % 2 else "usual"
                rows.append(Case("p", str(i), "xyz"[i % 3], "g", r, arm, 30 + rng.gauss(0, 6) - own * (i % 2), 0, None))
        wrong += time_saved(rows)["lo"] > 3
    assert wrong / runs < 0.08


def test_a_pilot_at_the_error_limit_is_rarely_called_within_it():
    rng, wrong, runs = random.Random(11), 0, 500
    for _ in range(runs):
        rows = [Case("p", str(i), "xy"[i % 4 > 1], "g", "r", "ai" if i % 2 else "usual", 9, 0,
                     "wrong" if rng.random() < (0.08 if i % 2 else 0.04) else "right") for i in range(700)]
        wrong += quality(rows, 0.04)["status"] == "within"
    assert wrong / runs < 0.08
