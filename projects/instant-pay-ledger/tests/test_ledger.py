import json

import pytest
from fastapi.testclient import TestClient

from instantpay.api import app
from instantpay.ledger import Ledger, Rejected, sign

client = TestClient(app)


@pytest.fixture
def ledger():
    return Ledger()


def clean(ledger):
    r = ledger.reconcile()
    return not r["breaks"] and all(c["ok"] for c in r["checks"])


def test_same_key_pays_once(ledger):
    first, replayed = ledger.request_payout("key-00000001", "w1", 6000, "card")
    second, replayed_again = ledger.request_payout("key-00000001", "w1", 6000, "card")
    assert (replayed, replayed_again) == (False, True)
    assert first["id"] == second["id"]
    assert ledger.balance("w1") == 9600 + 8450 - 6000
    assert clean(ledger)


def test_same_key_different_amount_is_refused(ledger):
    ledger.request_payout("key-00000001", "w1", 6000, "card")
    with pytest.raises(Rejected):
        ledger.request_payout("key-00000001", "w1", 7000, "card")


def test_overdraw_and_inactive_card_are_refused(ledger):
    with pytest.raises(Rejected, match="available"):
        ledger.request_payout("key-00000001", "w1", 99999, "card")
    with pytest.raises(Rejected, match="not active"):
        ledger.request_payout("key-00000002", "w3", 1000, "card")
    ledger.advance_onboarding("w3")
    assert ledger.request_payout("key-00000002", "w3", 1000, "card")[0]["state"] == "settled"


def test_timeout_keeps_money_reserved_until_reconciled(ledger):
    p, _ = ledger.request_payout("key-00000001", "w2", 5000, "card", "timeout_after_paying")
    assert p["state"] == "unknown"
    assert ledger.balance("w2") == 6200
    assert [b["fix_to"] for b in ledger.reconcile()["breaks"]] == ["settled"]
    ledger.apply_partner_record(p["id"])
    assert clean(ledger)


@pytest.mark.parametrize("behaviour", ["ok", "duplicate_webhook", "out_of_order"])
def test_webhook_faults_settle_exactly_once(ledger, behaviour):
    p, _ = ledger.request_payout("key-00000001", "w1", 2500, "card", behaviour)
    assert p["state"] == "settled"
    assert ledger.balance("paid_out") == 2500
    assert clean(ledger)


def test_lost_webhook_shows_as_break(ledger):
    p, _ = ledger.request_payout("key-00000001", "w1", 2500, "ach", "lost_webhook")
    assert p["state"] == "sent"
    assert len(ledger.reconcile()["breaks"]) == 1


def test_decline_and_return_give_the_money_back(ledger):
    ledger.request_payout("key-00000001", "w1", 2500, "card", "declined")
    p, _ = ledger.request_payout("key-00000002", "w1", 2500, "ach")
    ledger.bank_return(p["id"])
    assert ledger.balance("w1") == 18050
    assert clean(ledger)


def test_entries_cannot_be_edited(ledger):
    with pytest.raises(Exception, match="append only"):
        ledger.db.execute("UPDATE entries SET cents=1")


def test_api_webhook_signature_and_retry():
    client.post("/api/reset")
    body = {"worker": "w2", "cents": 4000, "rail": "card", "behaviour": "timeout_after_paying"}
    pid = client.post("/api/payouts", json=body, headers={"Idempotency-Key": "key-api-0001"}).json()["payout"]["id"]
    event = json.dumps({"event_id": "e1", "ref": pid, "status": "settled"}).encode()
    assert client.post("/webhooks/partner", content=event, headers={"X-Signature": "no"}).status_code == 401
    assert client.post(f"/api/payouts/{pid}/retry").json()["state"] == "settled"
    late = client.post("/webhooks/partner", content=event, headers={"X-Signature": sign(event)})
    assert late.json() == {"result": "stale"}
    assert client.get("/api/reconciliation").json()["breaks"] == []
    assert client.get("/").status_code == 200
