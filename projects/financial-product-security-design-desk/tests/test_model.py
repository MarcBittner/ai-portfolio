import pytest
from designdesk import model
from designdesk.data import INITIATIVES


def rec(i, **kw):
    return model.analyze(i, **kw)["recommended"]


@pytest.mark.parametrize("i", list(INITIATIVES))
def test_risk_based_option_beats_checklist_at_plan(i):
    a = model.analyze(i)
    by = {o["id"]: o for o in a["options"]}
    assert a["recommended"] == "shaped"
    assert by["shaped"]["total_cost"] < by["checklist"]["total_cost"]


def test_deadline_rules_out_slow_option():
    a = model.analyze("instant-card-payout", deadline=5)
    assert a["recommended"] == "minimal"
    assert not {o["id"]: o for o in a["options"]}["shaped"]["feasible"]


def test_no_option_fits_gives_no_recommendation():
    a = model.analyze("instant-card-payout", deadline=1)
    assert a["recommended"] is None and "No option fits" in a["decision_record"]


def test_high_fraud_flips_to_heavier_controls():
    assert rec("mobile-deposit-limit-raise", fraud_x=4.0) == "checklist"
    assert rec("mobile-deposit-limit-raise", fraud_x=0.5) == "shaped"


def test_loss_math_for_one_threat():
    ini = INITIATIVES["instant-card-payout"]
    o = model.evaluate_option(ini, "minimal")
    assert o["unmitigated_by_threat"]["ato"] == 756_000
    assert o["residual_by_threat"]["ato"] == round(756_000 * 0.7 * 0.9)


def test_build_weeks_uses_two_streams():
    ini = INITIATIVES["instant-card-payout"]
    assert model.evaluate_option(ini, "shaped")["build_weeks"] == 6


def test_decision_record_names_owner_requirements_and_revisit_trigger():
    t = model.analyze("mobile-deposit-limit-raise")["decision_record"]
    assert "Head of Retail Deposits" in t and "Requirements for the delivery team" in t and "When to revisit" in t
