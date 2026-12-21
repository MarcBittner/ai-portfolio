import pytest
from fastapi.testclient import TestClient

from payout_ledger import service as svc
from payout_ledger.api import app, world
from payout_ledger.ledger import Ledger, LedgerError
from payout_ledger.webhooks import sign, verify

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    c.post("/v1/sandbox/reset")


def pay(scenario="ok", key="k1", amount=1_000_000, src="AED", dst="EUR"):
    q = c.post("/v1/quotes", json={"src": src, "dst": dst, "send_minor": amount}).json()
    return q, c.post("/v1/payouts", json={"quote_id": q["id"], "beneficiary": "b", "scenario": scenario}, headers={"Idempotency-Key": key})


def test_ledger_rejects_unbalanced_and_reverses():
    lg = Ledger()
    with pytest.raises(LedgerError):
        lg.post("t1", "bad", [("client", "USD", -5), ("fx_position", "USD", 4)])
    lg.post("t2", "ok", [("client", "USD", -5), ("fx_position", "USD", 5)])
    lg.reverse("t2", "undo")
    lg.reverse("t2", "undo")
    assert lg.trial_balance() == {"USD": 0}
    assert len(lg.entries) == 4 and lg.balances()["client"]["USD"] == 0


def test_idempotent_replay_does_not_pay_twice():
    _, r1 = pay()
    q = list(world.quotes)[0]
    r2 = c.post("/v1/payouts", json={"quote_id": q, "beneficiary": "b", "scenario": "ok"}, headers={"Idempotency-Key": "k1"})
    assert r2.headers["idempotent-replay"] == "true" and r2.json()["id"] == r1.json()["id"]
    assert len(world.payouts) == 1


def test_key_reuse_with_other_body_is_422_and_key_required():
    q, _ = pay()
    r = c.post("/v1/payouts", json={"quote_id": q["id"], "beneficiary": "other"}, headers={"Idempotency-Key": "k1"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "idempotency_key_reuse"
    assert c.post("/v1/payouts", json={"quote_id": q["id"], "beneficiary": "b"}).status_code == 400


def test_timeout_retry_pays_once():
    q, r = pay("timeout_then_ok")
    assert r.json()["status"] == "completed"
    assert sum(world.partners["bankA"].statement().values()) == q["receive_minor"]


def test_partial_fill_fails_over_without_overpaying():
    q, r = pay("partial_fill")
    assert r.json()["status"] == "completed" and r.json()["paid_minor"] == q["receive_minor"]


def test_total_outage_reverses_hold_and_ledger_stays_balanced():
    _, r = pay("total_outage")
    assert r.json()["status"] == "failed"
    led = c.get("/v1/ledger").json()
    assert led["balances"]["client"]["AED"] == 0 and set(led["trial_balance"].values()) == {0}


def test_version_shapes_differ():
    _, r = pay()
    pid = r.json()["id"]
    assert "paid_minor" in c.get(f"/v1/payouts/{pid}").json()
    old = c.get(f"/v1/payouts/{pid}", headers={"Api-Version": "2026-11-01"}).json()
    assert "amount_paid" in old and "paid_minor" not in old


def test_expired_quote_rejected():
    q = c.post("/v1/quotes", json={"src": "USD", "dst": "SGD", "send_minor": 50_000}).json()
    world.now += 120
    r = c.post("/v1/payouts", json={"quote_id": q["id"], "beneficiary": "b"}, headers={"Idempotency-Key": "x"})
    assert r.status_code == 409


def test_webhook_retry_and_dedupe_and_dead_letter():
    pay()
    ok = c.get("/v1/webhooks").json()
    assert ok["receiver_processed"] == 2
    c.post("/v1/sandbox/reset")
    c.post("/v1/webhooks/receiver", json={"mode": "down"})
    pay()
    d = c.get("/v1/webhooks").json()["deliveries"]
    assert [x["status"] for x in d if x["event"] == "evt_0001"] == [503, 503, 200]
    c.post("/v1/sandbox/reset")
    c.post("/v1/webhooks/receiver", json={"mode": "stale_secret"})
    pay()
    d = c.get("/v1/webhooks").json()
    assert d["receiver_processed"] == 0 and all(x["status"] == 401 for x in d["deliveries"])


def test_signature_tolerance_and_tamper():
    h = sign("{}", 1000)
    assert verify("{}", h, 1100) and not verify("{}", h, 2000) and not verify("{x}", h, 1000)


def test_reconciliation_finds_break_and_is_safe_to_run_twice():
    pay()
    r1 = c.post("/v1/reconciliation", json={"tamper": True}).json()
    assert len(r1["breaks"]) == 1 and r1["breaks"][0]["diff_minor"] == -100
    r2 = c.post("/v1/reconciliation", json={"tamper": True}).json()
    assert r2["rerun"] and len(world.breaks) == 1
    assert c.post("/v1/reconciliation", json={"day": "2026-12-20"}).json()["breaks"] == []


def test_unsupported_pair_is_422():
    assert c.post("/v1/quotes", json={"src": "AED", "dst": "AED", "send_minor": 10}).status_code == 422
    assert isinstance(svc.World().ledger, Ledger)
