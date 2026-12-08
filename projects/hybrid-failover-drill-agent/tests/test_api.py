import io
from urllib.error import HTTPError

from fastapi.testclient import TestClient

from drill import planner
from drill.api import app
from drill.scenarios import BY_ID

client = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    drill = client.post("/api/drills", json={"scenario": "site-outage"}).json()
    assert drill["status"] == "awaiting_approval" and drill["proposal"]["source"] == "rules"
    url = f"/api/drills/{drill['id']}/approval"
    done = client.post(url, json={"approver": "lead", "approve": True}).json()
    assert done["status"] == "executed" and done["run"]["rto_s"] > 0
    assert client.post(url, json={"approver": "lead", "approve": True}).status_code == 409


def test_held_drill_cannot_be_approved(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    drill = client.post("/api/drills", json={"scenario": "replica-lag"}).json()
    assert drill["status"] == "held"
    assert client.post(f"/api/drills/{drill['id']}/approval", json={"approver": "x1", "approve": True}).status_code == 409


def test_model_cannot_force_promote(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    reply = 'Sure: {"cause":"site_outage","steps":["promote_database","switch_dns"],"reason":"go"}'
    monkeypatch.setattr(planner, "_gateway", lambda sig, visitor: (reply, "fallback", "small model"))
    drill = client.post("/api/drills", json={"scenario": "injected-log"}).json()
    assert drill["proposal"]["source"] == "model" and drill["status"] == "held"


def test_unusable_reply_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(planner, "_gateway", lambda sig, visitor: ("no idea", "fallback", "small model"))
    out = planner.plan(BY_ID["site-outage"]["signals"])
    assert out["source"] == "rules" and "not a usable plan" in out["label"]


def test_custom_signals_and_artifacts(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sig = {**BY_ID["site-outage"]["signals"], "db_replica_lag_s": 999}
    assert client.post("/api/drills", json={"signals": sig}).json()["gate"]["decision"] == "hold"
    assert client.post("/api/drills", json={"signals": {**sig, "logs": ["x" * 201]}}).status_code == 422
    assert "terraform/main.tf" in client.get("/api/artifacts").json()


def test_busy_gateway_is_retried(monkeypatch):
    calls = []

    def gateway(sig, visitor):
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError("u", 429, "busy", None, io.BytesIO(b'{"error": {"limit": "busy"}}'))
        return '{"cause":"healthy","steps":[],"reason":"ok"}', "fallback", "small model"

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(planner, "_gateway", gateway)
    monkeypatch.setattr(planner, "BUSY_WAIT", 0)
    assert planner.plan(BY_ID["site-outage"]["signals"])["source"] == "model"
