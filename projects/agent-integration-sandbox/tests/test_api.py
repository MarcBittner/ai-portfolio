import pytest
from fastapi.testclient import TestClient

from agent_sandbox.api import app


@pytest.fixture()
def client():
    c = TestClient(app)
    c.post("/reset")
    return c


def test_health_and_ui(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "agent-integration-sandbox" in client.get("/").text


def test_run_approve_rollback_over_http(client):
    out = client.post("/run", json={"question": "Take $150 off deal D-1001"}).json()
    pid = out["pending"]["id"]
    assert client.post(f"/proposals/{pid}/approve").json()["status"] == "approved"
    deal = client.get("/t/101/deals", params={"id": "D-1001"}).json()["deals"][0]
    assert deal["amount"] == 29350
    assert client.post(f"/proposals/{pid}/rollback").json()["status"] == "rolled_back"
    assert client.post(f"/proposals/{pid}/approve").status_code == 409


def test_trace_export(client):
    out = client.post("/run", json={"question": "List the pending deals"}).json()
    spans = client.get(f"/traces/{out['id']}/otlp").json()["resourceSpans"][0]
    assert spans["scopeSpans"][0]["spans"][0]["name"] == "agent.request"


def test_validation(client):
    assert client.post("/run", json={"question": "x", "tenant": "9"}).status_code == 404
    assert client.post("/run", json={"question": "x", "planner": "z"}).status_code == 422
    assert client.post("/run", json={"question": "x" * 401}).status_code == 422
    assert client.get("/eval", params={"planner": "llm"}).status_code == 422


def test_eval_endpoint_and_raw_soap(client):
    assert client.get("/eval").json()["gate_passed"] is True
    assert client.get("/eval", params={"planner": "naive"}).json()["gate_passed"] is False
    assert client.post("/t/101/soap", content="<bad").status_code == 400
