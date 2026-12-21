import pytest
from fastapi.testclient import TestClient

from sei import auth
from sei.api import app, pipe


@pytest.fixture()
def c():
    pipe.reset()
    return TestClient(app)


def hdr(client_id="ops-console"):
    secret = auth.CLIENTS[client_id]["secret"]
    return {"Authorization": f"Bearer {auth.issue(client_id, secret)}"}


def ev(eid="evt-00000001", seq=1, **kw):
    base = {"event_id": eid, "type": "consume", "sku": "GLV-1042", "location": "OR-3", "quantity": 4, "seq": seq, "occurred_at": "2026-12-01T10:00:00Z"}
    return {**base, **kw}


def post(c, body, who="ops-console"):
    return c.post("/v1/events", json=body, headers=hdr(who))


def dash(c):
    return c.get("/v1/dashboard", headers=hdr()).json()


def test_duplicate_delivery_creates_one_transaction(c):
    assert post(c, ev()).json()["status"] == "posted"
    r = post(c, ev())
    assert r.status_code == 200 and r.json()["duplicate"] is True
    assert dash(c)["erp"]["transactions"] == 1


def test_same_id_different_payload_is_rejected(c):
    post(c, ev())
    assert post(c, ev(quantity=9)).status_code == 409


def test_out_of_order_event_waits_then_posts(c):
    assert post(c, ev("evt-00000003", seq=3)).json()["status"] == "waiting_for_earlier"
    post(c, ev("evt-00000001", seq=1))
    assert post(c, ev("evt-00000002", seq=2)).json()["status"] == "posted"
    assert {e["event_id"]: e["status"] for e in c.get("/v1/events", headers=hdr()).json()}["evt-00000003"] == "posted"
    assert dash(c)["stream_totals"]["GLV-1042@OR-3"] == -12


def test_incomplete_event_is_held_then_completed(c):
    bad = ev()
    del bad["location"]
    r = post(c, bad).json()
    assert r["status"] == "quarantined" and r["problems"][0]["field"] == "location"
    assert c.patch("/v1/events/evt-00000001", json={"location": "OR-3"}, headers=hdr()).json()["status"] == "posted"


def test_consume_with_negative_quantity_is_a_contract_violation(c):
    assert post(c, ev(quantity=-2)).json()["problems"][0]["field"] == "quantity"


def test_reused_seq_is_quarantined(c):
    post(c, ev())
    assert post(c, ev("evt-00000002", seq=1)).json()["status"] == "quarantined"


def test_outage_retries_then_posts_once(c):
    c.post("/v1/ops/erp", json={"outage": True}, headers=hdr())
    assert post(c, ev()).json()["status"] == "pending_erp"
    c.post("/v1/ops/retry", headers=hdr())
    c.post("/v1/ops/erp", json={"outage": False}, headers=hdr())
    c.post("/v1/ops/retry", headers=hdr())
    d = dash(c)
    assert d["by_status"] == {"posted": 1} and d["erp"]["transactions"] == 1 and d["duplicate_erp_transactions"] == 0


def test_lost_reply_retry_does_not_duplicate(c):
    c.post("/v1/ops/erp", json={"lose_next_reply": True}, headers=hdr())
    assert post(c, ev()).json()["status"] == "pending_erp"
    assert dash(c)["drift_vs_erp"]
    c.post("/v1/ops/retry", headers=hdr())
    d = dash(c)
    assert d["erp"]["transactions"] == 1 and d["duplicate_erp_transactions"] == 0 and not d["drift_vs_erp"]


def test_dead_letter_after_max_attempts_and_replay(c):
    c.post("/v1/ops/erp", json={"outage": True}, headers=hdr())
    post(c, ev())
    for _ in range(6):
        c.post("/v1/ops/retry", headers=hdr())
    assert dash(c)["by_status"] == {"dead_letter": 1}
    c.post("/v1/ops/erp", json={"outage": False}, headers=hdr())
    assert c.post("/v1/ops/replay/evt-00000001", headers=hdr()).json()["status"] == "posted"


def test_trace_explains_failure(c):
    c.post("/v1/ops/erp", json={"outage": True}, headers=hdr())
    post(c, ev())
    t = c.get("/v1/events/evt-00000001/trace", headers=hdr()).json()
    assert any("503" in s["what"] for s in t["trace"])


def test_scopes_and_tokens(c):
    assert c.post("/v1/events", json=ev()).status_code == 401
    assert post(c, ev(), who="par-analytics").status_code == 403
    assert c.get("/v1/dashboard", headers=hdr("inventory-service")).status_code == 403
    assert c.post("/v1/ops/retry", headers=hdr("par-analytics")).status_code == 403
    assert c.get("/v1/dashboard", headers=hdr("par-analytics")).status_code == 200
    assert c.post("/auth/token", json={"client_id": "ops-console", "client_secret": "nope"}).status_code == 401


def test_token_tamper_and_expiry():
    t = auth.issue("ops-console", "demo-ops", now=1000)
    assert auth.verify(t, now=1000 + 10)
    assert auth.verify(t, now=1000 + auth.TTL_S + 1) is None
    h, b, s = t.split(".")
    assert auth.verify(f"{h}.{b}x.{s}") is None


def test_contract_and_health_are_public(c):
    assert c.get("/health").status_code == 200
    assert "event_id" in c.get("/contract").json()["properties"]
