import math

import pytest

from limitdesk.engine import DEFAULT_RULES, RuleError, replay
from limitdesk.fleet import build

DATA = build()
TUNED = [
    {"channel": "board_temp", "kind": "above", "limit": 45, "hold": 5, "severity": "critical"},
    {"channel": "bus_voltage", "kind": "below", "limit": 26, "hold": 5, "severity": "critical"},
    {"channel": "board_temp", "kind": "rise", "limit": 3.5, "hold": 5, "severity": "warning"},
    {"channel": "link_margin", "kind": "silent", "limit": 20, "hold": 0, "severity": "warning"},
]


def test_instant_limits_raise_false_issues_and_miss_the_lost_link():
    score = replay(DATA, DEFAULT_RULES)["score"]
    assert score["caught"] == 1
    assert score["false_issues"] >= 3


def test_tuned_rules_catch_both_faults_with_no_false_issue():
    result = replay(DATA, TUNED)
    assert (result["score"]["caught"], result["score"]["false_issues"]) == (2, 0)
    heat = next(i for i in result["issues"] if i["unit"] == "unit-b")
    assert heat["moved"][0]["channel"] == "board_temp"
    assert len(heat["alerts"]) >= 2


def test_prometheus_file_carries_the_hold_time():
    assert "expr: board_temp > 45\n    for: 5s" in replay(DATA, TUNED)["prometheus"]


@pytest.mark.parametrize(("field", "value"), [("limit", math.nan), ("limit", "4"), ("hold", -1), ("channel", "x"), ("channel", [])])
def test_a_wrong_rule_names_its_field(field, value):
    with pytest.raises(RuleError) as error:
        replay(DATA, [{**TUNED[0], field: value}])
    assert error.value.field == f"rules[0].{field}"
