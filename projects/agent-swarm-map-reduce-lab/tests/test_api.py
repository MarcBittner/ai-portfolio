import pytest
from fastapi.testclient import TestClient

from swarm import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_and_overview(client):
    assert client.get("/health").json()["status"] == "ok"
    o = client.get("/api/overview").json()
    assert o["violations"] > 100 and len(o["strategies"]) == 4
    assert "<title>" in client.get("/").text


def test_run_each_strategy(client):
    for s in ("single", "naive", "sharded_vote", "routed"):
        r = client.post("/api/run", json={"strategy": s}).json()
        assert r["tp"] + r["fn"] == sum(v["truth"] for v in r["by_class"].values())
        assert "accepted" not in r
    assert client.post("/api/run", json={"strategy": "nope"}).status_code == 422


def test_adjudicate_without_gateway_says_no_model_answered(client):
    a = client.post("/api/adjudicate").json()
    assert a["tier"] == "offline" and a["answered"] == 0 and len(a["rows"]) == 3
    assert all(r["agrees"] is None for r in a["rows"])


def test_summary_falls_back_to_template(client):
    s = client.post("/api/summary").json()
    assert s["model_written"] is False and "F1" in s["text"]


def test_gateway_reply_is_used_when_grounded(client, monkeypatch):
    from swarm import llm
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("VIOLATION duplicate charge", "fallback", "small CPU model"))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    a = client.post("/api/adjudicate").json()
    assert a["tier"] == "fallback" and a["answered"] == 3
