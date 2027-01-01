from tracer_train import choose


def test_the_smaller_number_wins_a_near_tie():
    assert choose.proposed_number({0: 900, 20: 955, 40: 958, 80: 930}) == 20


def test_a_change_inside_the_spread_of_the_seeds_is_no_gain():
    assert not choose.is_gain([880, 900, 930], [910, 920, 940])
    assert choose.is_gain([880, 890, 900], [960, 965, 970])
