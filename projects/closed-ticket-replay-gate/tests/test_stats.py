import pytest

from replaygate.stats import fisher_more, tickets_needed, worst_case


def test_worst_case_with_no_errors_is_the_closed_form():
    # 0 wrong of n: 1 - 0.05 ** (1/n). 59 clean tickets is the first count that proves 5 %.
    assert worst_case(0, 59) == pytest.approx(1 - 0.05 ** (1 / 59), abs=1e-6)
    assert worst_case(0, 58) > 0.05 > worst_case(0, 59)
    assert worst_case(0, 148) > 0.02 > worst_case(0, 149)


def test_worst_case_with_errors_matches_the_published_acceptance_table():
    # Classic 95/95 sampling plan: 59 with 0 failures, 93 with 1, 124 with 2.
    assert worst_case(1, 92) > 0.05 > worst_case(1, 93)
    assert worst_case(2, 123) > 0.05 > worst_case(2, 124)


def test_worst_case_edges():
    assert worst_case(0, 0) == 1
    assert worst_case(5, 5) == 1


def test_tickets_needed_counts_further_clean_tickets():
    assert tickets_needed(0, 0, 0.05) == 59
    assert tickets_needed(0, 20, 0.05) == 39
    assert tickets_needed(1, 90, 0.05) == 3
    assert tickets_needed(0, 59, 0.05) == 0


def test_fisher_against_hand_count():
    # 3 wrong of 3 inside, 0 of 3 outside: one arrangement in C(6,3) = 20.
    assert fisher_more(3, 3, 3, 6) == pytest.approx(1 / 20)
    # 2 or more of the 3 wrong inside: (3*3 + 1) / 20.
    assert fisher_more(2, 3, 3, 6) == pytest.approx(10 / 20)
    assert fisher_more(0, 3, 3, 6) == pytest.approx(1)
