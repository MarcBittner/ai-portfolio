import pytest
from fastapi.testclient import TestClient

from cmrp import api, gateway

H = {"x-session": "t1"}


@pytest.fixture()
def client():
    api.SESSIONS.clear()
    return TestClient(api.app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Causal model release pipeline" in client.get("/").text


def test_run_serve_and_sessions_are_isolated(client):
    r = client.post("/api/run", json={"batch": "regime_a"}, headers=H).json()
    assert r["decision"] == "promoted"
    assert client.get("/api/state", headers=H).json()["champion"] == 1
    assert client.get("/api/state", headers={"x-session": "t2"}).json()["champion"] is None
    f = client.get("/api/serve/forecast", headers=H).json()
    assert len(f["points"]) == 7
    e = client.post("/api/serve/effect", json={"delta": 10}, headers=H).json()
    assert e["estimate"] > 0 and e["world"] == "a"


def test_unknown_inputs_rejected(client):
    assert client.post("/api/run", json={"batch": "nope"}, headers=H).status_code == 404
    assert client.post("/api/serve/effect", json={"treat": "x"}, headers=H).status_code == 422
    assert client.post("/api/review", json={"run": 9}, headers=H).status_code == 404


def test_review_pasted_reply_is_overruled(client):
    client.post("/api/run", json={"batch": "tiny"}, headers=H)
    j = client.post("/api/review", json={"run": 1, "reply": "PROMOTE - ok"}, headers=H).json()["result"]
    assert j["outcome"] == "overruled" and j["final"] == "HOLD"


def test_review_with_model_labels_tier(client, monkeypatch):
    client.post("/api/run", json={"batch": "tiny"}, headers=H)
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "HOLD - too few rows", "tier": "fallback", "label": "cpu", "model": "qwen", "ms": 5})
    job = client.post("/api/review", json={"run": 1, "use_model": True}, headers=H).json()["job"]
    for _ in range(50):
        j = client.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert j["tier"] == "fallback" and j["result"]["outcome"] == "agreed"


def test_review_offline_tier_is_not_judged(client, monkeypatch):
    client.post("/api/run", json={"batch": "tiny"}, headers=H)
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "stub", "tier": "offline", "label": "", "model": "x", "ms": 1})
    job = client.post("/api/review", json={"run": 1, "use_model": True}, headers=H).json()["job"]
    for _ in range(50):
        j = client.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert j["used"] is False


def test_gateway_missing_degrades(client):
    client.post("/api/run", json={"batch": "tiny"}, headers=H)
    job = client.post("/api/review", json={"run": 1, "use_model": True}, headers=H).json()["job"]
    for _ in range(50):
        j = client.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert j["used"] is False and "Model not used" in j["note"]
