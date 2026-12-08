import time

from fastapi.testclient import TestClient

from sor import api, gateway

c = TestClient(api.app)


def _wait(job):
    for _ in range(100):
        r = c.get(f"/api/job/{job}").json()
        if r["state"] == "done":
            return r
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_page_health_state():
    assert c.get("/health").json()["status"] == "ok"
    assert "Security ownership router" in c.get("/").text
    s = c.get("/api/state").json()
    assert len(s["chain"]) == 3 and s["alerts"]


def test_offline_tier_is_not_a_verdict(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "real", "tier": "offline", "label": "", "model": "x", "ms": 1})
    r = _wait(c.post("/api/triage/F1").json()["job"])
    assert r["verdict"] is None and "offline" in r["note"]


def test_model_verdict_and_blocked_brief(monkeypatch):
    reply = {"text": "noise.", "tier": "free", "label": "", "model": "m", "ms": 1}
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: reply)
    assert _wait(c.post("/api/triage/F5").json()["job"])["verdict"] == "noise"
    reply["text"] = "No data was accessed."
    assert _wait(c.post("/api/brief").json()["job"])["accepted"] is False


def test_log_refuses_broken_chain():
    chain = c.get("/api/state").json()["chain"]
    assert c.post("/api/log/append", json={"chain": chain, "entry": {"a": 1}}).status_code == 200
    chain[0]["entry"]["actor"] = "someone else"
    assert c.post("/api/log/append", json={"chain": chain, "entry": {"a": 1}}).status_code == 409
    assert c.post("/api/log/verify", json={"chain": chain}).json()["broken_at"] == 1
