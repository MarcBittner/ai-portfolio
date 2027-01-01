import pytest
from helpers import ANSWERS, SETTINGS, dataset, make_map, one_step, ticket

from replaygate.live import run_live, weight


def closed():
    return dataset([ticket(i, "Reset link") for i in range(300)])


def test_weights_by_hand():
    # Limit 5 %, alarm rate 20 %. Each wrong reply counts 20/5 = 4, each right one 80/95.
    wrong, right = weight(0.05)
    assert 2.718281828 ** wrong == pytest.approx(4)
    assert 2.718281828 ** right == pytest.approx(80 / 95)


def test_three_wrong_among_nine_stops_the_step_from_the_next_day():
    # 4**3 * (80/95)**6 = 22.8 >= 20, so day 1 is the last day it sends alone.
    day1 = [ticket(i, "Login guide" if i < 3 else "Reset link", day=1) for i in range(9)]
    day2 = [ticket(20 + i, "Login guide", day=2) for i in range(5)]
    r = run_live(closed(), day1 + day2, make_map(one_step()), ANSWERS, SETTINGS)
    assert r["stops"][0]["step"] == "s1" and r["stops"][0]["day"] == 1
    assert (r["stops"][0]["wrong"], r["stops"][0]["sent"]) == (3, 9)
    assert r["totals"] == {"tickets": 14, "sent_alone": 9, "wrong_sent": 3, "wrong_without_stop": 8}


def test_three_wrong_among_ten_is_not_yet_proof():
    # 4**3 * (80/95)**7 = 19.2 < 20
    day1 = [ticket(i, "Login guide" if i < 3 else "Reset link", day=1) for i in range(10)]
    r = run_live(closed(), day1, make_map(one_step()), ANSWERS, SETTINGS)
    assert r["stops"] == []


def test_a_step_that_was_not_cleared_sends_nothing():
    few = dataset([ticket(i, "Reset link") for i in range(20)])
    r = run_live(few, [ticket(1, "Login guide", day=1)], make_map(one_step()), ANSWERS, SETTINGS)
    assert r["totals"]["sent_alone"] == 0 and r["cleared"] == []
