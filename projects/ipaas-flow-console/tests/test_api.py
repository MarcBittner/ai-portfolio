from fastapi.testclient import TestClient

from flowconsole.api import app

c = TestClient(app)


def setup_function():
    c.post("/api/reset")


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "Integration flow console" in c.get("/").text


def test_triage_loop_over_http():
    s = c.get("/api/samples/shop-unknown-sku").json()
    r = c.post("/api/runs", json={"flow": s["flow"], "payload": s["payload"]}).json()
    assert r["status"] == "failed"
    fix = r["error"]["fix"]
    c.put("/api/lookups", json={**fix, "value": "ITM-3001"})
    assert c.post(f"/api/runs/{r['id']}/retry").json()["status"] == "ok"
    assert c.get("/api/overview").json()["health"]["shop-order-to-erp"]["alert"] is False


def test_unknown_flow_and_table_are_404():
    assert c.post("/api/runs", json={"flow": "nope", "payload": {}}).status_code == 404
    assert c.put("/api/lookups", json={"table": "nope", "key": "a", "value": "b"}).status_code == 404
    assert c.post("/api/runs/999/retry").status_code == 404


def test_garbage_sftp_payload_is_a_failed_run_not_a_500():
    r = c.post("/api/runs", json={"flow": "3pl-tracking-to-shop", "payload": {"name": "x.csv"}}).json()
    assert r["status"] == "failed" and r["error"]["field"] == "payload"
