import pytest
from fastapi.testclient import TestClient

from growth_plan import api, llm


@pytest.fixture
def client():
    return TestClient(api.create_app())


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "30 days" in client.get("/").text


def test_channels_plan_scenario(client):
    d = client.get("/api/channels").json()
    assert d["total_won"] == 112 and len(d["channels"]) == 7
    assert len(client.get("/api/plan").json()["weeks"]) == 4
    assert client.get("/api/scenario?shift=50").json()["net"] > 0


def test_summary_without_gateway(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    m = client.post("/api/summary").json()["model"]
    assert m["tier"] == "offline" and m["text"] == ""


def test_summary_off_topic_discarded(client, monkeypatch):
    monkeypatch.setattr(llm, "draft_summary", lambda f, v="": {"tier": "fallback", "label": "small model", "text": "hello there friend"})
    m = client.post("/api/summary").json()["model"]
    assert m["text"] == "" and "did not use the data" in m["label"]
