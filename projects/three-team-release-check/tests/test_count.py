from releasecheck import count


def test_the_count_on_the_40_pairs_with_known_truth():
    result = count.count()
    assert (result["pairs"], result["release_or_stop"], result["falls"], result["good"]) == (40, 24, 16, 8)
    assert result["check"] == {"right": 37, "right_of_release_or_stop": 23, "falls_slipped": 0, "good_held": 1}
    assert result["average_rule"] == {"right": 14, "right_of_release_or_stop": 14, "falls_slipped": 8, "good_held": 2}
