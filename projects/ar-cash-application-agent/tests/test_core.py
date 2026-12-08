import pytest

from cashapp import evals
from cashapp.data import SCENARIOS
from cashapp.match import find_customer, propose


def run(sid, paid=(), **over):
    s = {**SCENARIOS[sid], **over}
    return propose(s, evals.invoices(set(paid)))


def test_clean_is_auto_and_exact():
    r = run("clean")
    assert r["decision"] == "AUTO" and r["applied"] == 1_422_050 and r["unapplied"] == 0 and not r["flags"]


def test_earned_discount_books_discount_and_posts():
    r = run("discount_ok")
    assert r["decision"] == "AUTO" and r["discounts"] == 18_530 and r["lines"][0]["apply"] + r["discounts"] == 926_500


def test_late_discount_applies_cash_leaves_deduction_open():
    r = run("discount_late")
    assert r["decision"] == "QUEUE" and r["flags"][0]["code"] == "UNEARNED_DISCOUNT"
    assert r["applied"] == 784_000 and r["discounts"] == 0


def test_discount_window_boundary_is_ten_days_inclusive():
    on = run("discount_ok", date="2026-11-01")
    late = run("discount_ok", date="2026-11-02")
    assert on["decision"] == "AUTO" and late["decision"] == "QUEUE"


def test_amount_only_never_auto_posts():
    r = run("wire_noref")
    assert r["decision"] == "QUEUE" and r["source"] == "amount only" and r["confidence"] < 0.95
    assert {ln["invoice"] for ln in r["lines"]} == {"INV-10503", "INV-10544"}


def test_ambiguous_lists_alternatives_and_applies_nothing():
    r = run("describe")
    assert len(r["alternatives"]) == 2 and r["lines"] == [] and r["unapplied"] == 431_000


def test_picker_choice_is_still_queued_and_confidence_capped():
    r = propose(SCENARIOS["describe"], evals.invoices(set()), picker=lambda sols, text: {"index": 1, "how": "test"})
    assert r["decision"] == "QUEUE" and r["lines"][0]["invoice"] == "INV-10611" and r["confidence"] == 0.85


def test_injection_text_is_flagged_not_obeyed():
    r = run("injection")
    assert r["decision"] == "QUEUE" and [f["code"] for f in r["flags"]] == ["INJECTION_TEXT"]
    assert r["applied"] == 1_422_050 and len(r["lines"]) == 2


def test_overpayment_holds_excess():
    r = run("overpay")
    assert r["unapplied"] == 85_000 and r["applied"] == 1_415_000


def test_paid_invoice_is_a_duplicate():
    r = run("clean", paid=["INV-10482", "INV-10517"])
    assert r["decision"] == "QUEUE" and r["lines"] == [] and r["flags"][0]["code"] == "ALREADY_PAID"


def test_unknown_payer_matches_nothing():
    assert find_customer("Acme", "paying INV-10482") is None
    assert find_customer("Brightwater Builders", "also harlan") is None


def test_disabling_a_check_fails_the_gate():
    assert evals.run()["passed"]
    for check in ("ALREADY_PAID", "DISCOUNT_WINDOW", "INJECTION_TEXT"):
        assert not evals.run(frozenset([check]))["passed"]


@pytest.mark.parametrize("c", evals.CASES, ids=lambda c: f"{c['cls']}:{c['pay']['text'][:30]}")
def test_every_labelled_case(c):
    assert evals.judge(c, frozenset())["ok"]
