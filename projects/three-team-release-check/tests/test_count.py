"""The 40 made-up pairs: these numbers are what the page shows, so they are pinned."""
from releasecheck.pairs import the_count


def test_the_count_over_forty_pairs():
    result = the_count()
    assert result["pairs"] == 40
    check, average = result["check"], result["average"]
    assert (check["right"], check["slipped"], check["falls"], check["held"], check["good"]) == (32, 0, 16, 1, 8)
    assert (average["right"], average["slipped"], average["held"]) == (14, 8, 2)


def test_the_average_rule_misses_every_fall_hidden_by_an_improvement():
    result = the_count()
    assert result["average"]["by_truth"]["improvement that hides a fall"] == 0
    assert result["check"]["by_truth"]["improvement that hides a fall"] == 8
