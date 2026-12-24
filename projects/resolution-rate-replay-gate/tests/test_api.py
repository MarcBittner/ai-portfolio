import pytest
from fastapi.testclient import TestClient

from replaygate.api import app

client = TestClient(app)
FIXED = {"policy_window": True, "store_amounts": True, "cancel_article": True, "request_key": True}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_refused_publish_keeps_the_live_version():
    r = client.post("/api/publish", json={"settings": {"approve_all": True}, "based_on": 1})
    assert r.status_code == 409 and r.json()["detail"]["reasons"]
    assert client.get("/api/state").json()["version"] == 1


def test_publish_then_stale_publish_then_reset():
    assert client.post("/api/publish", json={"settings": FIXED, "based_on": 1}).json()["version"] == 2
    stale = client.post("/api/publish", json={"settings": FIXED, "based_on": 1})
    assert stale.status_code == 409 and "version 2" in stale.json()["detail"]["reasons"][0]
    client.post("/api/reset")
    assert client.get("/api/state").json()["version"] == 1


def test_reply_only_for_tickets_the_agent_got_right():
    assert client.post("/api/tickets/T-101/reply", json={}).status_code == 409
    ok = client.post("/api/tickets/T-101/reply", json=FIXED)
    assert ok.status_code == 200 and ok.json()["source"].startswith("Rule-based")
    assert client.post("/api/tickets/T-999/reply", json={}).status_code == 404


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Replay tickets" in client.get("/").text
