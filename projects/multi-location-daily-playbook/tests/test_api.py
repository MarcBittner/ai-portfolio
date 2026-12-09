import pytest
from fastapi.testclient import TestClient

from playbook.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "multi-location-daily-playbook" in c.get("/").text


def test_forecast_rows():
    j = c.get("/api/forecast").json()
    assert len(j["rows"]) == 6 and j["backtest"]["model_mape"] < j["backtest"]["naive_mape"]


def test_invoices_counts():
    assert len(c.get("/api/invoices?second_pass=false").json()["lines"]) == 6
    assert len(c.get("/api/invoices").json()["lines"]) == 4


def test_brief_offline_and_unknown_location():
    r = c.post("/api/brief", json={"loc": "campus"}).json()
    assert r["tier"] == "offline" and "468" in r["text"]
    assert c.post("/api/brief", json={"loc": "nowhere"}).status_code == 404


def test_decide_close_and_lock():
    h = {"x-session": "t1"}
    assert c.post("/api/decide", json={"id": "staff-campus", "verdict": "accept"}, headers=h).status_code == 200
    r = c.post("/api/close-day", headers=h).json()
    assert r["total_cents"] == 18400
    assert c.post("/api/decide", json={"id": "staff-harbor", "verdict": "accept"}, headers=h).status_code == 409
    assert c.post("/api/decide", json={"id": "nope", "verdict": "accept"}, headers={"x-session": "t2"}).status_code == 404
    assert c.get("/api/audit", headers=h).json()["chain_ok"]


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"]
