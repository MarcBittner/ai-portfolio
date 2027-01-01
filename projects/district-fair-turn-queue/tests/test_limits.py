"""Five runs of each setting against a limit written down before the first run."""

import pytest

from fairturn.rush import FAIR_LIMIT_SECONDS

assert FAIR_LIMIT_SECONDS == 2.0


@pytest.mark.parametrize("attempt", range(5))
def test_fair_turns_keep_the_other_districts_within_the_limit(stack, attempt):
    _, result = stack.run("fair")
    print("fair", result["others_longest_wait"], result["quiet_longest_wait"], result["big_total"])
    assert result["others_longest_wait"] <= FAIR_LIMIT_SECONDS


@pytest.mark.parametrize("attempt", range(5))
def test_one_line_does_not(stack, attempt):
    _, result = stack.run("one_line")
    print("one_line", result["others_longest_wait"], result["quiet_longest_wait"], result["big_total"])
    assert result["others_longest_wait"] > FAIR_LIMIT_SECONDS
