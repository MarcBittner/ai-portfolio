import pytest
from fastapi.testclient import TestClient

from payoutdesk import core
from payoutdesk.api import app

client = TestClient(app)


def book(gateway="card"):
    return {"do": "book", "job": "j1", "vendor": "v1", "gateway": gateway}


def on(do, **more):
    return {"do": do, "order": "o1", **more}


def post(steps, safe=True):
    return client.post("/api/run", json={"safe": safe, "steps": steps}).json()


def faults(view):
    return [f for row in view["check"] for f in row["faults"]]


@pytest.mark.parametrize("gateway", ["card", "wallet"])
def test_repeated_webhook_is_applied_once(gateway):
    v = post([book(gateway), on("pay", delivery="twice")])
    assert v["accounts"] == {"gateway": 310000, "vendor": -263500, "commission": -46500}
    assert [e["verdict"] for e in v["log"]] == ["applied", "applied", "ignored"] and not faults(v)


def test_first_written_handler_counts_the_repeat_twice():
    v = post([book(), on("pay", delivery="twice")], safe=False)
    assert v["accounts"]["gateway"] == 620000 and faults(v)


def test_forged_webhook_cannot_release_a_payout():
    steps = [book(), on("forge"), on("deliver"), on("payout")]
    assert post(steps)["accounts"]["gateway"] == 0
    assert "vendor paid for money the client never sent" in faults(post(steps, safe=False))


def test_payout_waits_for_acceptance_and_goes_once():
    early = post([book(), on("pay", delivery="once"), on("payout")])
    assert early["orders"][0]["payouts"] == 0 and "has not accepted" in early["log"][-1]["text"]
    v = post([book(), on("pay", delivery="once"), on("deliver"), on("payout"), on("payout")])
    assert v["orders"][0]["payouts"] == 1 and v["accounts"]["gateway"] == v["orders"][0]["commission"] and not faults(v)


@pytest.mark.parametrize("gateway", ["card", "wallet"])
def test_refund_before_payment_is_held_then_applied(gateway):
    steps = [book(gateway), on("pay", delivery="lost"), on("refund")]
    held = post(steps)
    assert held["log"][-1]["verdict"] == "held" and not held["entries"]
    fixed = post(steps + [{"do": "reconcile"}])
    assert fixed["orders"][0]["status"] == "refunded" and set(fixed["accounts"].values()) == {0} and not faults(fixed)


def test_reconciliation_finds_a_lost_webhook():
    steps = [book("wallet"), on("pay", delivery="lost")]
    assert faults(post(steps))
    v = post(steps + [{"do": "reconcile"}])
    assert v["orders"][0]["status"] == "paid" and not faults(v)


def test_refund_after_payout_names_the_amount_to_recover():
    v = post([book(), on("pay", delivery="once"), on("deliver"), on("payout"), on("refund")])
    assert faults(v) == ["refunded after payout: recover $2,635.00 from the vendor"]


def test_match_ranks_the_vendor_with_the_skills_first():
    m = core.match("j1")
    assert m[0]["id"] == "v1" and m[0]["score"] == 100 and "lacks payments" in m[1]["why"]


def test_bad_steps_are_refused():
    assert client.post("/api/run", json={"steps": [{"do": "pay", "order": "o1", "delivery": "sometimes"}]}).status_code == 422
    assert client.post("/api/run", json={"steps": [{"do": "reconcile"}] * (core.MAX_STEPS + 1)}).status_code == 422
    assert post([on("payout")])["log"][-1]["text"] == "no such order"
