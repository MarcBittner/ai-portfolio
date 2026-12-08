from fastapi.testclient import TestClient

from itadvisor.api import app

client = TestClient(app)


def test_health_page_and_ingest():
    assert client.get("/health").json() == {"status": "ok"}
    assert "IT investment assistant" in client.get("/").text
    body = client.post("/api/ingest", json={}).json()
    assert len(body["assets"]) == 16 and body["unresolved"] == []


def test_ask_answers_and_abstains():
    a = client.post("/api/ask", json={"question": "What depends on the orders database?"}).json()
    assert a["retrieval"]["asset"] == "orders-db" and a["tier"] == "offline" and a["paths"]
    assert client.post("/api/ask", json={"question": "who won the football match"}).json()["abstained"]


def test_gate_blocks_then_simulates():
    blocked = client.post("/api/propose", json={"asset": "orders-db", "action": "retire"}).json()
    assert blocked["status"] == "blocked" and "order-api" in blocked["blockers"]
    assert client.post(f"/api/decide/{blocked['id']}", json={"approve": True}).status_code == 409
    ok = client.post("/api/propose", json={"asset": "fax-server", "action": "retire"}).json()
    assert client.post(f"/api/decide/{ok['id']}", json={"approve": True}).json()["status"] == "simulated"


def test_bad_exports_are_422():
    r = client.post("/api/ingest", json={"exports": {"inventory_csv": "nope", "settings": ""}})
    assert r.status_code == 422
