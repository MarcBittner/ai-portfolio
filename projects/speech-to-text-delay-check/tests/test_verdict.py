from sttdelay.verdict import WAYS, judge, slowest_in_a_hundred


def test_slowest_in_a_hundred_is_the_nearest_rank_of_the_single_times():
    assert slowest_in_a_hundred(list(range(1, 101))) == 99
    assert slowest_in_a_hundred(list(range(1, 417))) == 412  # four of 416 are slower
    assert slowest_in_a_hundred([5, 1, 3]) == 5


def results(delays_ms, errors, speakers=4):
    return {
        "ref_words": 1000,
        "sizes_mb": {"full": 150.0, "small": 60.0},
        "times_ms": {w: {str(speakers): [[delays_ms[w]] * 100]} for w in WAYS},
        "errors": {w: {str(speakers): errors[w]} for w in WAYS},
    }


DELAYS = {"full-one": 2000, "full-batch": 1500, "small-one": 900, "small-batch": 700}
ERRORS = {"full-one": 50, "full-batch": 50, "small-one": 80, "small-batch": 85}


def test_fewest_wrong_words_wins_among_the_ways_that_are_quick_enough():
    out = judge(results(DELAYS, ERRORS), 4, 1600)
    assert out["take"] == "full-batch"
    assert [r["under"] for r in out["rows"]] == [False, True, True, True]


def test_moving_the_limit_changes_the_way_to_take():
    assert judge(results(DELAYS, ERRORS), 4, 1000)["take"] == "small-one"
    assert judge(results(DELAYS, ERRORS), 4, 800)["take"] == "small-batch"


def test_no_way_quick_enough_is_said_and_the_quickest_is_named():
    out = judge(results(DELAYS, ERRORS), 4, 500)
    assert out["take"] is None
    assert out["quickest"] == "small-batch"
    assert out["headline"].startswith("None of the four is quick enough")


def test_a_batch_of_one_is_not_preferred_over_one_by_one():
    delays = {"full-one": 500, "full-batch": 490, "small-one": 800, "small-batch": 800}
    assert judge(results(delays, ERRORS, speakers=1), 1, 1000)["take"] == "full-one"


def test_exactly_at_the_limit_counts_as_under():
    assert judge(results(DELAYS, ERRORS), 4, 700)["take"] == "small-batch"


def test_wrong_words_are_per_hundred_spoken_words():
    rows = judge(results(DELAYS, ERRORS), 4, 1600)["rows"]
    assert [r["wrong_per_hundred"] for r in rows] == [5.0, 5.0, 8.0, 8.5]


def test_a_slower_small_copy_is_said_as_a_finding():
    delays = {"full-one": 900, "full-batch": 900, "small-one": 1200, "small-batch": 1300}
    text = " ".join(judge(results(delays, ERRORS), 4, 2000)["findings"])
    assert "waits 33% more than with the full-size model" in text


def test_batching_that_helps_the_slowest_but_not_the_typical_wait_says_both():
    data = results(DELAYS, ERRORS)
    data["times_ms"]["full-one"]["4"] = [[500] * 98 + [2000] * 2]
    data["times_ms"]["full-batch"]["4"] = [[800] * 98 + [1500] * 2]
    text = " ".join(judge(data, 4, 1600)["findings"])
    assert "Batching the full-size model: the slowest in a hundred waits 25% less, the typical wait is 60% longer." in text


def test_an_8_bit_copy_that_writes_differently_by_batch_size_is_said():
    data = results(DELAYS, ERRORS)
    data["errors"]["small-batch"] = {"2": 80, "4": 85}
    text = " ".join(judge(data, 4, 1600)["findings"])
    assert "between 8.0 and 8.5" in text
