from speedcheck.verdict import compare, decide

ALL = [True] * 40


def lose(*indexes):
    return [i not in indexes for i in range(40)]


def test_same_answers_show_no_difference_but_keep_a_range():
    result = compare(ALL, ALL)
    assert result["difference"] == 0 and result["low"] < 0 < result["high"]
    assert result["seen"] == "no difference can be seen"


def test_many_lost_questions_are_seen_as_worse():
    result = compare(ALL, lose(*range(10)))
    assert result["difference"] == -10 and result["high"] < 0
    assert result["seen"] == "worse"


def test_the_range_is_agresti_and_mins():
    before, after = lose(0, 1), lose(2, 3, 4, 5, 6)
    result = compare(before, after)
    # b = 5 lost, c = 2 gained, n = 40: diff -3/42, sd sqrt(5 + 2 + 1 - 9/42) / 42
    assert abs(result["low"] - 40 * (-3 / 42 - 1.959964 * (8 - 9 / 42) ** 0.5 / 42)) < 0.05
    assert result["lost"] == 5 and result["gained"] == 2


def test_release_needs_a_range_that_rules_out_a_loss_of_more_than_four():
    assert decide(low=-1.9, new_invented=0, faster=True)["release"]
    assert decide(low=-4.0, new_invented=0, faster=True)["release"]
    assert not decide(low=-4.7, new_invented=0, faster=True)["release"]
    assert not decide(low=0.0, new_invented=1, faster=True)["release"]
    assert not decide(low=0.0, new_invented=0, faster=False)["release"]
