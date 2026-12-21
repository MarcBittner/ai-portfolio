import pytest
from fastapi.testclient import TestClient

from cltrace.api import app, shop

client = TestClient(app)
H = {"Idempotency-Key": "k1"}


@pytest.fixture(autouse=True)
def _fresh():
    shop.reset()


def order(oid="A1", amt=12000, key="k1", disclosure=True):
    return client.post("/api/checkout", json={"order_id": oid, "amount_cents": amt, "disclosure_shown": disclosure}, headers={"Idempotency-Key": key})


def test_replay_returns_same_order_without_second_event():
    assert order().json()["replayed"] is False
    assert order().json()["replayed"] is True
    assert len(shop.queue) == 1


def test_key_reuse_for_other_order_is_422():
    order()
    r = order(oid="A2")
    assert r.status_code == 422 and r.json()["detail"]["rule"] == "API-1"


def test_no_disclosure_is_refused_and_audited():
    r = order(disclosure=False)
    assert r.json()["detail"]["rule"] == "REG-1"
    assert shop.audit.entries[-1]["kind"] == "rejected"


def test_duplicate_delivery_posts_once_and_balances():
    client.post("/api/flags", json={"duplicate_next": True})
    order()
    d = client.post("/api/deliver").json()
    assert d == {"posted": 1, "duplicates_ignored": 1, "dead_lettered": 0}
    r = client.get("/api/evidence").json()
    assert all(x["pass"] for x in r["rules"])


def test_ledger_outage_dead_letters_then_replay_reconciles():
    client.post("/api/flags", json={"ledger_down": True})
    order()
    assert client.post("/api/deliver").json()["dead_lettered"] == 1
    ev = client.get("/api/evidence").json()
    assert not next(x for x in ev["rules"] if x["id"] == "REG-6")["pass"]
    client.post("/api/flags", json={"ledger_down": False})
    assert client.post("/api/replay-dead").json()["posted"] == 1
    assert next(x for x in client.get("/api/evidence").json()["rules"] if x["id"] == "REG-6")["pass"]


def test_refund_rules():
    order()
    client.post("/api/deliver")
    assert client.post("/api/refund", json={"order_id": "A1", "amount_cents": 100, "days_since_purchase": 61}).json()["detail"]["rule"] == "REG-3"
    big = {"order_id": "A1", "amount_cents": 60000, "days_since_purchase": 5}
    order("A2", 90000, "k2")
    big["order_id"] = "A2"
    assert client.post("/api/refund", json=big).json()["detail"]["rule"] == "REG-5"
    assert client.post("/api/refund", json={**big, "approver": "requester"}).status_code == 422
    assert client.post("/api/refund", json={**big, "approver": "lead"}).status_code == 200
    assert client.post("/api/refund", json={**big, "approver": "lead"}).json()["detail"]["rule"] == "REG-4"


def test_tamper_breaks_audit_chain():
    order()
    client.post("/api/deliver")
    assert client.get("/api/evidence").json()["first_broken"] is None
    assert client.post("/api/tamper").json()["first_broken"] == 1


def test_review_blocks_dropping_idempotency():
    r = client.post("/api/review", json={"change": "Drop the idempotency key to cut latency"}).json()
    assert r["verdict"] == "block" and r["findings"][0]["rule"] == "no-idempotency"


def test_review_warns_sync_and_passes_clean():
    assert client.post("/api/review", json={"change": "Call the ledger inline from checkout"}).json()["verdict"] == "discuss"
    assert client.post("/api/review", json={"change": "Add a retry budget metric"}).json()["verdict"] == "ok"
