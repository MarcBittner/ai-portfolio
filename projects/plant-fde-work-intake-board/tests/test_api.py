import pytest
from fastapi.testclient import TestClient

from fdeboard import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["intake"] == 8


def test_backlog_and_shipped(client):
    b = client.get("/api/backlog").json()
    assert len(b["ranked"]) == 6 and len(b["other"]) == 2
    assert len(client.get("/api/shipped").json()) == 3


def test_report_and_validation(client):
    r = client.post("/api/report", json={"text": "Press stops 6 hours a week waiting on maintenance.", "use_model": False}).json()
    assert r["source"] == "rules" and r["result"]["fields"]["loss"] == "downtime"
    assert client.post("/api/report", json={"text": "short"}).status_code == 422


def test_eval_and_index(client):
    assert client.get("/api/eval").json()["gate_ok"] is True
    assert "Plant FDE work intake board" in client.get("/").text
