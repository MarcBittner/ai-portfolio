"""Expected values were worked out by hand from the rules in the README, not read from the program."""

from datetime import date

import pytest
from helpers import MON, finding, project, review

from weekplan.models import Item, Policy
from weekplan.rules import barred, fix_due, level
from weekplan.workdays import Workdays


@pytest.mark.parametrize(
    "severity,data,exposure,exploited,expected",
    [
        ("critical", "none", "internal", False, 3),  # the scanner shouts, nothing is behind it
        ("medium", "card", "internet", False, 2),  # the scanner shrugs, card data is behind it
        ("high", "identity", "internet", False, 1),
        ("high", "identity", "internal", False, 2),
        ("high", "customer", "internal", False, 3),
        ("low", "card", "internal", False, 4),
        ("critical", "none", "internet", True, 1),
        ("low", "none", "internal", False, 4),
        ("critical", "card", "internet", True, 1),
    ],
)
def test_data_at_risk_leads_and_the_scanner_only_adjusts(severity, data, exposure, exploited, expected):
    got, steps = level(Item(**finding(severity=severity, data=data, exposure=exposure, exploited=exploited)))
    assert got == expected
    assert steps[0].startswith("Starts at")


def test_a_critical_hole_near_card_data_never_gets_more_than_30_days():
    policy = Policy(fix_days=[45, 60, 90, 180])
    card = Item(**finding(severity="critical", data="card", arrived="2027-01-04"))
    other = Item(**finding(severity="critical", data="identity", arrived="2027-01-04"))
    assert fix_due(card, policy)[0] == date(2027, 2, 3)
    assert "30 days" in fix_due(card, policy)[1]
    assert fix_due(other, policy)[0] == date(2027, 2, 18)


def test_red_lines():
    assert barred(Item(**review(data="card")), "light")
    assert barred(Item(**review(data="identity")), "light")
    assert barred(Item(**review(data="none", ai_acts=True)), "light")
    assert barred(Item(**review(data="customer")), "light") is None
    assert barred(Item(**review(launch_fixed=True)), "move_launch")
    assert barred(Item(**project(audit="SOC 2 evidence", due="2027-01-22")), "pause")
    assert barred(Item(**project()), "pause") is None
    assert barred(Item(**finding(data="card")), "vendor")
    assert barred(Item(**finding(severity="high", data="identity", exposure="internet")), "extend_fix")  # P1
    assert barred(Item(**finding(severity="critical", data="card")), "extend_fix")
    assert barred(Item(**finding(severity="medium", data="card", exposure="internet")), "extend_fix") is None


def test_working_days_skip_weekends_and_holidays():
    w = Workdays(MON, 2, [date(2027, 1, 18)])
    assert w.count == 9
    assert w.day(5) == date(2027, 1, 19)
    assert w.index(date(2027, 1, 18)) == 4  # a holiday counts as the working day before it
    assert w.index(date(2027, 1, 17)) == 4
    assert w.index(date(2027, 1, 8)) == -1
