from fastapi.testclient import TestClient

from aws_design_tradeoff_planner import gateway
from aws_design_tradeoff_planner.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "trade-off planner" in client.get("/").text


def test_plan_returns_two_designs_and_honours_edits():
    body = {"brief": "100 rps, $5,000 a month, 3 engineers", "overrides": {"budget_usd": 10, "engineers": "x"}}
    d = client.post("/api/plan", json=body).json()
    assert len(d["designs"]) == 2
    assert d["source"]["budget_usd"] == "edited" and d["requirements"]["engineers"] == 3
    assert d["verdict"] == "push back"


def test_summary_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Only $7 a month!", "free", ""))
    d = client.post("/api/summary", json={"brief": "100 rps"}).json()
    assert d["source"] == "template" and "7" in d["reason"]


def test_summary_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.post("/api/summary", json={"brief": "100 rps"}).json()["source"] == "template"
