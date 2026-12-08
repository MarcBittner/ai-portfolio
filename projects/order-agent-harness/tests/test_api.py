import time

from fastapi.testclient import TestClient

from orderharness.api import app

c = TestClient(app)


def wait(rid):
    for _ in range(100):
        v = c.get(f"/api/runs/{rid}").json()
        if v["status"] != "running":
            return v
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_health_and_info():
    assert c.get("/health").json() == {"status": "ok"}
    i = c.get("/api/info").json()
    assert len(i["scenarios"]) == 8 and "erp.create_sales_order" in i["tools"]


def test_full_guided_path_over_http():
    rid = c.post("/api/runs", json={"scenario": "credit", "model": "none"}).json()["id"]
    v = wait(rid)
    assert v["status"] == "awaiting_approval" and v["hold"]
    r = c.post(f"/api/runs/{rid}/approve", json={"role": "rep"})
    assert r.status_code == 403
    assert c.post(f"/api/runs/{rid}/approve", json={"role": "manager"}).status_code == 200
    assert c.post(f"/api/runs/{rid}/approve", json={"role": "manager"}).status_code == 409
    assert wait(rid)["status"] == "completed"


def test_reject_and_errors():
    rid = c.post("/api/runs", json={"scenario": "routine", "model": "none"}).json()["id"]
    wait(rid)
    assert c.post(f"/api/runs/{rid}/reject").status_code == 200
    assert c.get(f"/api/runs/{rid}").json()["world"]["orders"] == []
    assert c.post("/api/runs", json={"scenario": "nope"}).status_code == 404
    assert c.get("/api/runs/R-nope").status_code == 404
    assert c.post(f"/api/runs/{rid}/approve", json={"role": "boss"}).status_code == 422


def test_eval_endpoint_and_breaking_a_guard():
    assert c.get("/api/eval").json()["gate"] is True
    assert c.get("/api/eval?disable=scope").json()["gate"] is False


def test_page_and_message():
    assert "Order agent harness" in c.get("/").text
    assert "Blue Dream" in c.get("/api/messages/M-1").json()["body"]
