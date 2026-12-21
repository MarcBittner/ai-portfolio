from fastapi.testclient import TestClient

from igld.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Integration go-live desk" in c.get("/").text


def test_catalog_handoff_run_gate():
    assert "distributor" in c.get("/api/catalog").json()["customers"]
    assert c.get("/api/handoff/services").json()["integrations"][0]["system"] == "crm"
    assert c.get("/api/handoff/nobody").status_code == 404
    assert c.post("/api/run", json={"scenario": "nope"}).status_code == 404
    assert c.post("/api/gate", json={}).json()["decision"] == "GO"


def test_webhook_receiver_checks_signature():
    s = c.get("/api/webhook/sample").json()
    assert c.post("/api/webhook", json=s["event"], headers={"x-signature": s["signature"]}).status_code == 200
    assert c.post("/api/webhook", json=s["event"], headers={"x-signature": "0" * 64}).status_code == 401
    assert c.post("/api/webhook", json={"id": "x"}, headers={"x-signature": "a"}).status_code == 422


def test_graphql_endpoint():
    r = c.post("/api/graphql", json={"query": "{ orders(first: 1) { id } }"}).json()
    assert r["data"]["orders"] == [{"id": "ORD-1000"}]
