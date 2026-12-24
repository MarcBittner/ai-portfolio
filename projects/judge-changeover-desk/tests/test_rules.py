"""Cases worked out by hand. Each one is small enough to check on paper."""
import pytest

from changeover.rules import Row, against_people, bridge_of, held_out, judge_cell, leader_line, people_needed, shift_of
from changeover.stats import interval, line

T = 3


def row(person, week, v3=None, v4=None, human=None, kept=True, customer="C1"):
    return Row(f"{person}-{week}", week, customer, person, "Software", "Checking", v3, v4, human, kept)


def paired(shift, people=12, noise=1.0, human=True, step=3.0):
    """Two overlap weeks. The noise cancels inside each person, so the mean shift is exact."""
    rows = []
    for i in range(people):
        for week, sign in ((11, 1), (12, -1)):
            base = 40 + step * i + 5 * (week - 11)
            rows.append(row(f"p{i}", week, base, shift(base) + sign * noise, base if human else None))
    return rows


def bent(x):
    return 80 + 0.4 * (x - 56) if x > 56 else 80 - 2.2 * (56 - x)


def test_interval_by_hand():
    # mean 2, sd 1, t for 2 degrees 4.303: 4.303 / sqrt(3) = 2.484
    got = interval([1, 2, 3])
    assert (got.mean, round(got.half, 3), got.n) == (2, 2.484, 3)


def test_line_by_hand():
    assert line([(0, 1), (2, 5), (4, 9)]) == (1, 2)
    assert line([(3, 1), (3, 5)]) == (3, 0)


def test_two_sessions_of_one_person_count_as_one():
    rows = [row("a", 11, 50, 60), row("a", 12, 50, 64), row("b", 11, 50, 58)]
    got = shift_of(rows)
    assert (got.mean, got.n) == (10, 2)  # a: 12, b: 8


def test_people_needed_by_hand():
    # sd 3, goal 1.5: n=17 gives 2.120*3/4.123=1.543, n=18 gives 2.110*3/4.243=1.492
    assert people_needed(3, 1.5) == 18


def test_same_ruler_goes_out_as_it_is():
    got = judge_cell(paired(lambda x: x + 1), T, start=13)
    assert got["verdict"] == "as_is" and got["shift"]["mean"] == 1


def test_held_out_misses_equal_a_fit_without_that_person():
    rows = paired(lambda x: 10 + 1.3 * x)
    got = held_out(rows, lambda r: r.v4, lambda r: r.v3)
    for r, miss in got:
        a, b = line([(s.v4, s.v3) for s in rows if s.who != r.who])
        assert miss == pytest.approx(r.v3 - a - b * r.v4)
    assert len(got) == len(rows)


def test_a_steady_shift_gets_a_bridge_back_to_the_old_scale():
    rows = paired(lambda x: x + 10)
    got = judge_cell(rows, T, start=13)
    assert got["verdict"] == "bridge"
    assert bridge_of(rows).to_old(70) == pytest.approx(60, abs=0.3)


def test_a_bent_shift_cannot_be_bridged_and_needs_the_history_scored_again():
    # Steep up to 56, much flatter above it: the average shift hides that, the thirds do not.
    rows = paired(bent, people=24, step=1.5, noise=0.5)
    rows += [row(f"p{i}", w, 50) for i in range(12) for w in (9, 10)]
    got = judge_cell(rows, T, start=13)
    assert got["verdict"] == "rescore"
    assert got["job"]["todo"] == 24


def test_a_customer_whose_transcripts_are_gone_starts_a_new_series():
    rows = paired(bent, people=24, step=1.5, noise=0.5)
    rows += [row(f"p{i}", 9, 50) for i in range(6)] + [row(f"q{i}", 9, 50, kept=False, customer="C2") for i in range(6)]
    got = judge_cell(rows, T, start=13)
    assert got["methods"] == {"C1": "rescore", "C2": "new_series"}
    assert got["job"]["todo"] == 6


def test_a_judge_further_from_the_human_raters_does_not_replace_the_old_one():
    rows = []
    for i in range(12):
        for week in (11, 12):
            base = 40 + 3 * i
            rows.append(row(f"p{i}", week, base + (1 if week == 11 else -1), 55 + 14 * ((i * 7 + week) % 3 - 1), base))
        rows.append(row(f"p{i}", 13, None, 55))
    got = judge_cell(rows, T, start=13)
    assert got["verdict"] == "keep" and got["job"]["todo"] == 12


def test_agreement_with_the_raters_by_hand():
    # Humans 10, 20, ... 80. v3 keeps the order. v4 swaps the two lowest: 1 of 28 pairs is wrong.
    rows = [row(f"p{i}", 11, 10 * i + 10, {0: 20, 1: 10}.get(i, 10 * i + 10), 10 * i + 10) for i in range(8)]
    got = against_people(rows)
    assert got["old"] == 100 and got["new"] == pytest.approx(100 * 27 / 28)


def test_no_human_ratings_means_no_release():
    assert judge_cell(paired(lambda x: x + 1, human=False), T, start=13)["verdict"] == "rate"


def test_too_few_people_asks_for_more_and_says_how_many():
    rows = []
    for i in range(20):
        base = 40 + 2 * i
        rows.append(row(f"p{i:02}", 11, base, base + (4 if i % 2 else -2) if i < 8 else None, base if i < 8 else None))
    got = judge_cell(rows, T, start=13)
    assert got["verdict"] == "more" and got["need"] > 8
    assert got["job"]["todo"] == got["need"] - 8  # one session each


def test_no_shift_on_average_is_not_the_same_scale():
    # v4 is half as steep: +8 for low scores, -8 for high ones, 0 on average.
    rows = paired(lambda x: 59 + 0.5 * (x - 59))
    assert abs(shift_of(rows).mean) < 1
    assert judge_cell(rows, T, start=13)["verdict"] == "bridge"


def leader(shift_after, change, people=10):
    rows = []
    for i in range(people):
        wobble = 1 if i % 2 else -1
        rows += [row(f"p{i}", w, 50 + i) for w in (9, 10, 11, 12)]
        rows += [row(f"p{i}", w, None, 50 + i + change + wobble + shift_after) for w in (13, 14)]
    return rows


def test_leader_line_separates_the_people_from_the_judge():
    rows = leader(10, 0)
    raw = leader_line(rows, "raw", 13)
    assert raw["word"] == "up" and raw["change"] == 10
    b = bridge_of(paired(lambda x: x + 10))
    fixed = leader_line(rows, "bridge", 13, b)
    assert fixed["word"] == "no clear change" and abs(fixed["change"]) < 0.5


def test_a_real_gain_is_not_corrected_away():
    b = bridge_of(paired(lambda x: x - 6))
    rows = leader(-6, 5)
    assert leader_line(rows, "raw", 13)["word"] == "down" or leader_line(rows, "raw", 13)["change"] == -1
    assert leader_line(rows, "bridge", 13, b)["word"] == "up"


def test_as_is_allows_for_the_shift_that_is_left():
    rows = leader(0, 2)
    shift = shift_of(paired(lambda x: x + 2))
    assert leader_line(rows, "raw", 13)["word"] == "up"
    assert leader_line(rows, "as_is", 13, shift=shift)["word"] == "no clear change"


def test_a_group_of_four_is_hidden():
    assert leader_line(leader(0, 9, people=4), "raw", 13)["word"] == "hidden"


def test_new_series_makes_no_comparison():
    got = leader_line(leader(10, 0), "new_series", 13)
    assert got["word"] == "new series" and got["change"] is None
