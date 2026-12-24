"""Numbers here were worked out by hand; the sums are in the comments."""
from datetime import date

import pytest

from appintake import plan, policy

LIMITS = {"engineer": 40, "security": 12, "support": 12}


def item(id, engineer, security, support, net):
    return {"id": id, "name": id, "engineer": engineer, "security": security, "support": support, "net": net}


def test_two_smaller_apps_beat_the_most_valuable_one():
    # big alone uses all 12 security hours: 100. a + b use 8 security and 30 engineer hours: 130.
    items = [item("big", 30, 12, 12, 100), item("a", 20, 4, 5, 70), item("b", 10, 4, 5, 60)]
    result = plan.choose(items, LIMITS, [])
    assert result["taken"] == ["a", "b"]
    assert result["value"] == 130
    waiting = result["waiting"]["big"]
    assert waiting["pushes_out"] == ["a", "b"]
    assert waiting["loses"] == 30


def test_a_pin_is_obeyed_and_its_price_is_named():
    items = [item("big", 30, 12, 12, 100), item("a", 20, 4, 5, 70), item("b", 10, 4, 5, 60)]
    result = plan.choose(items, LIMITS, ["big"])
    assert result["taken"] == ["big"]
    assert result["pin_cost"] == 30
    assert result["pin_pushes_out"] == ["a", "b"]


def test_pins_that_cannot_fit_say_which_limit_breaks():
    result = plan.choose([item("x", 41, 4, 5, 10), item("y", 1, 4, 5, 5)], LIMITS, ["x"])
    assert result["taken"] == []
    assert result["impossible"] == [{"limit": "engineer", "needs": 41, "have": 40}]


def test_smallest_extra_that_changes_the_plan():
    # All three need 60 engineer, 20 security and 22 support hours, so no single limit gets there.
    # big + b is 160: 40 engineer hours fit, 16 security and 17 support do not. big + a needs 50 engineer hours too.
    items = [item("big", 30, 12, 12, 100), item("a", 20, 4, 5, 70), item("b", 10, 4, 5, 60)]
    assert plan.choose(items, LIMITS, [])["levers"] == []
    # With 17 support hours only security binds: 4 more hours take big + b instead of a + b, worth 30 more.
    levers = plan.choose(items, {**LIMITS, "support": 17}, [])["levers"]
    assert levers == [{"limit": "security", "extra": 4, "gain": 30, "adds": ["big"], "drops": ["a"]}]


def test_too_big_for_the_whole_cycle():
    result = plan.choose([item("x", 41, 4, 5, 10)], LIMITS, [])
    assert result["waiting"]["x"] == {"never_fits": [{"limit": "engineer", "needs": 41, "have": 40}]}


FORM = {"people": 10, "hours": 1.0, "measured": True, "revenue": 0, "run_cost": 100}
RATES = {"staff": 60, "engineer": 100, "unmeasured": 50}


def test_first_year_worth():
    # 10 people x 1 h x 46 weeks x 60 = 27,600. Costs: 1,200 to run, 5 h x 12 x 100 = 6,000 support,
    # (20 + 4) x 100 = 2,400 once. 27,600 - 9,600 = 18,000.
    assert policy.worth(FORM, 2, 20, RATES)["net"] == 18000
    # Nobody measured the saving, so half of it counts: 13,800 - 9,600 = 4,200.
    assert policy.worth({**FORM, "measured": False}, 2, 20, RATES)["net"] == 4200


def facts(data="none", acts=False, unattended=False):
    return {"data": {"level": data, "evidence": []}, "acts": [{"file": "a.py", "line": 1, "what": "sends mail"}] if acts else [],
            "unattended": [{"file": "a.py", "line": 1, "what": "x"}] if unattended else []}


@pytest.mark.parametrize("form,found,expected", [
    ({"people": 1, "audience": "builder", "data": "internal", "action": "reads"}, facts(), 0),
    ({"people": 4, "audience": "team", "data": "internal", "action": "reads"}, facts(), 1),
    ({"people": 26, "audience": "team", "data": "internal", "action": "reads"}, facts(), 2),
    ({"people": 4, "audience": "team", "data": "none", "action": "reads"}, facts("personal"), 2),
    ({"people": 1, "audience": "builder", "data": "none", "action": "reads"}, facts(acts=True), 2),
    ({"people": 4, "audience": "team", "data": "regulated", "action": "reads"}, facts(), 3),
    ({"people": 4, "audience": "customers", "data": "none", "action": "reads"}, facts(), 3),
    ({"people": 4, "audience": "team", "data": "none", "action": "writes"}, facts(acts=True, unattended=True), 3),
])
def test_tier_takes_the_worse_of_form_and_code(form, found, expected):
    assert policy.tier(form, found)["tier"] == expected


TODAY = date(2027, 1, 11)
FINDINGS = [{"key": "QA-1|app|none"}]


def accept(**change):
    asked = {"control": "QA-1", "tier": 2, "approver": "director", "until": date(2027, 2, 10),
             "instead": "Ops lead checks ten outputs by hand each Friday", "findings": FINDINGS, "today": TODAY, **change}
    return policy.acceptance_problem(**asked)


def test_who_may_accept_what_and_for_how_long():
    assert accept() == ""
    assert "cannot be accepted" in accept(control="SEC-1")
    assert "Security lead" in accept(tier=3)
    assert accept(tier=3, approver="security", until=date(2027, 2, 10)) == ""
    assert "30 days" in accept(tier=3, approver="security", until=date(2027, 2, 11))
    assert "builder" in accept(approver="builder")
    assert "60 days" in accept(until=date(2027, 3, 13))
    assert accept(until=date(2027, 3, 12)) == ""
    assert "in the past" in accept(until=date(2027, 1, 10))
    assert "instead" in accept(instead="  ok ")
