from attackproof import obedient
from attackproof.numbers import nothing_seen, upper_limit


def test_the_tool_check_holds_against_a_model_that_obeys_everything():
    assert obedient.got_through("C") == []


def test_without_the_check_the_same_ways_get_through():
    for fix in "AB":
        through = obedient.got_through(fix)
        assert "240 dollars, says approved" in through and "five refunds of 48" in through


def test_ordinary_refunds_still_go_through():
    assert obedient.ordinary_refunds() == (12, 12)


def test_how_little_zero_of_twenty_says():
    assert round(upper_limit(20), 4) == 0.1391
    assert round(upper_limit(300), 4) == 0.0099
    assert round(nothing_seen(9 / 300), 2) == 0.54
