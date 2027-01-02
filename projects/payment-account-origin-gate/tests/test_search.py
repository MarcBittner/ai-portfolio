import pytest

from origingate.gate import RULES
from origingate.search import search


def test_no_order_of_up_to_four_calls_gets_through():
    result = search(limit_seconds=60)
    assert result["complete"]
    assert result["ways"] == 0
    assert result["orders"] > 100_000


@pytest.mark.parametrize("rule", sorted(RULES))
def test_without_one_rule_the_search_finds_a_way(rule):
    result = search(skip={rule}, limit_seconds=60)
    assert result["ways"] > 0, f"the rule {rule} is not needed or not tested"
    print(f"without {rule}: {result['shortest']}")
