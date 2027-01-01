from helperpick import rule


def way(n, right, price, wrong_money=0):
    return {"way": n, "right": right, "wrong_money": wrong_money, "month_price": price}


def test_the_cheapest_way_that_is_good_enough_wins():
    assert rule.build_first([way(1, 14, 80), way(2, 16, 81), way(3, 16, 130)]) == 1
    assert rule.build_first([way(1, 13, 80), way(2, 14, 81), way(3, 16, 130)]) == 2


def test_one_wrong_amount_rules_a_way_out():
    assert rule.build_first([way(1, 16, 80, wrong_money=1), way(2, 15, 81, wrong_money=2), way(3, 14, 130)]) == 3


def test_none_can_be_the_answer():
    assert rule.build_first([way(1, 13, 80), way(2, 13, 81), way(3, 16, 130, wrong_money=1)]) is None
