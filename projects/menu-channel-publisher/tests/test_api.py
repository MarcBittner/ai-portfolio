import pytest
from fastapi.testclient import TestClient

from menupub import db, worker
from menupub.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def state():
    return client.get("/api/state").json()


def drain():
    with db.connect() as c:
        c.execute("UPDATE jobs SET run_after = now()")
    while worker.run_once():
        with db.connect() as c:
            c.execute("UPDATE jobs SET run_after = now()")


def by_channel(s):
    names = {c["id"]: c["name"] for c in s["channels"]}
    return {names[j["channel_id"]]: j for j in s["jobs"]}


def test_publish_retries_a_rate_limit_and_stops_on_bad_data():
    client.post("/api/publish")
    drain()
    jobs = by_channel(state())
    assert jobs["Delivery marketplace"]["status"] == "done" and jobs["Delivery marketplace"]["attempts"] == 2
    assert jobs["Menu board"]["status"] == "failed" and jobs["Menu board"]["attempts"] == 1
    board = state()["channels"][3]
    r = client.post("/api/short-names", json={"channel_id": board["id"], "item_id": jobs["Menu board"]["item_id"],
                                              "name": "Brisket Mac"})
    assert r.status_code == 200
    drain()
    assert [c["out_of_date"] for c in state()["channels"]] == [0, 0, 0, 0]


def test_a_second_publish_joins_the_waiting_job_and_sends_nothing_new():
    client.post("/api/publish")
    client.post("/api/publish")
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM jobs").fetchone()["n"] == 4
    drain()
    client.post("/api/publish")
    drain()
    assert by_channel(state())["Kiosk"]["status"] == "unchanged"


def test_a_repeated_order_is_stored_once():
    body = {"channel_id": 1, "external_id": "WEB-9", "lines": [{"item_id": 5, "qty": 1, "paid_cents": 395}]}
    first = client.post("/api/orders", json=body).json()
    assert client.post("/api/orders", json=body).json()["id"] == first["id"]
    assert first["status"] == "in_pos"
    assert sum(o["external_id"] == "WEB-9" for o in state()["orders"]) == 1


def test_stale_channel_order_is_rejected_then_settled():
    bad = next(o for o in state()["orders"] if o["status"] == "rejected")
    assert bad["error_code"] == "PRICE_MISMATCH"
    note = client.post(f"/api/orders/{bad['id']}/explain").json()
    assert bad["external_id"] in note["text"]
    assert client.post(f"/api/orders/{bad['id']}/settle").json() == {"status": "in_pos"}
    assert client.post(f"/api/orders/{bad['id']}/settle").status_code == 409


def test_sold_out_item_is_rejected_from_a_channel_not_yet_updated():
    client.post("/api/items/5/availability", json={"available": False})
    assert client.post("/api/channels/1/test-order/5").json()["error_code"] == "SOLD_OUT"
    drain()
    assert client.post("/api/channels/1/test-order/5").status_code == 409


def test_bad_input():
    assert client.post("/api/items/999/availability", json={"available": False}).status_code == 404
    assert client.post("/api/short-names", json={"channel_id": 4, "item_id": 4, "name": "x" * 30}).status_code == 422
    assert client.get("/health").json()["status"] == "ok"
