import pytest

from medication_donation import rules, state_rules

BASE = {
    "days_to_expiry": 120,
    "controlled": False,
    "cold_chain": False,
    "storage": "ambient",
    "cold_chain_validated": True,
    "recalled": False,
    "interstate": False,
    "donor_registered": True,
    "quantity": 10,
}

CHECK_ORDER = [
    "EXPIRED",
    "SHELF_LIFE",
    "CONTROLLED_SUBSTANCE",
    "RECALL_HOLD",
    "COLD_CHAIN",
    "INTERSTATE_TRANSFER",
    "DONOR_REGISTRATION",
    "QUANTITY_RANGE",
]


def evaluate(state: str, **overrides):
    facts = {**BASE, **overrides}
    return rules.evaluate(state_rules.get(state), facts)


def failed_codes(checks):
    return [c["code"] for c in checks if not c["passed"]]


def test_table_has_fifty_states_and_dc():
    rows = state_rules.all_rules()
    codes = {r["state"] for r in rows}
    assert len(rows) == 51
    assert len(codes) == 51
    assert "DC" in codes
    assert "TX" in codes and "NY" in codes and "HI" in codes


def test_all_pass_line_passes_and_checks_are_ordered():
    outcome, checks = evaluate("OH")
    assert outcome == "pass"
    assert [c["code"] for c in checks] == CHECK_ORDER
    assert all(c["passed"] for c in checks)


@pytest.mark.parametrize(
    ("state", "days", "expected_outcome", "expected_code"),
    [
        ("OH", 90, "pass", None),
        ("OH", 89, "reject", "SHELF_LIFE"),
        ("NY", 120, "reject", "SHELF_LIFE"),
        ("NY", 180, "pass", None),
        ("HI", 60, "pass", None),
        ("HI", -1, "reject", "EXPIRED"),
    ],
)
def test_state_minimum_shelf_life_and_expiry(state, days, expected_outcome, expected_code):
    outcome, checks = evaluate(state, days_to_expiry=days)
    assert outcome == expected_outcome
    if expected_code is None:
        assert failed_codes(checks) == []
    else:
        assert expected_code in failed_codes(checks)


def test_interstate_transfer_depends_on_destination_state():
    outcome, checks = evaluate("TX", days_to_expiry=200, interstate=True)
    assert outcome == "pass"
    outcome, checks = evaluate("HI", days_to_expiry=200, interstate=True)
    assert outcome == "reject"
    assert failed_codes(checks) == ["INTERSTATE_TRANSFER"]


def test_donor_registration_quarantines_only_where_required():
    outcome, checks = evaluate("CA", donor_registered=False)
    assert outcome == "quarantine"
    assert failed_codes(checks) == ["DONOR_REGISTRATION"]
    outcome, checks = evaluate("OH", donor_registered=False)
    assert outcome == "pass"


def test_cold_chain_needs_validated_refrigerated_or_frozen_storage():
    outcome, checks = evaluate("OH", cold_chain=True, cold_chain_validated=False, storage="refrigerated")
    assert outcome == "quarantine"
    assert failed_codes(checks) == ["COLD_CHAIN"]
    outcome, checks = evaluate("OH", cold_chain=True, cold_chain_validated=True, storage="ambient")
    assert outcome == "quarantine"
    assert failed_codes(checks) == ["COLD_CHAIN"]
    outcome, _ = evaluate("OH", cold_chain=True, cold_chain_validated=True, storage="refrigerated")
    assert outcome == "pass"
    outcome, _ = evaluate("OH", cold_chain=True, cold_chain_validated=True, storage="frozen")
    assert outcome == "pass"


def test_recalled_sku_quarantines_and_controlled_rejects():
    outcome, checks = evaluate("OH", recalled=True)
    assert outcome == "quarantine"
    assert failed_codes(checks) == ["RECALL_HOLD"]
    outcome, checks = evaluate("OH", controlled=True)
    assert outcome == "reject"
    assert failed_codes(checks) == ["CONTROLLED_SUBSTANCE"]


def test_reject_beats_quarantine():
    outcome, checks = evaluate("OH", controlled=True, recalled=True, cold_chain=True, cold_chain_validated=False)
    assert outcome == "reject"
    assert set(failed_codes(checks)) == {"CONTROLLED_SUBSTANCE", "RECALL_HOLD", "COLD_CHAIN"}


@pytest.mark.parametrize(
    ("quantity", "expected"),
    [(0, "reject"), (-3, "reject"), (1, "pass"), (10000, "pass"), (10001, "reject")],
)
def test_quantity_range(quantity, expected):
    outcome, checks = evaluate("OH", quantity=quantity)
    assert outcome == expected
    if expected == "reject":
        assert failed_codes(checks) == ["QUANTITY_RANGE"]


def test_new_york_is_stricter_than_ohio_for_the_same_line():
    assert evaluate("OH", days_to_expiry=150)[0] == "pass"
    assert evaluate("NY", days_to_expiry=150)[0] == "reject"
