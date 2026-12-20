import pytest
from fastapi.testclient import TestClient

from optdesk import llm
from optdesk.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "options desk" in c.get("/").text


def test_analyze_with_summary_offline_label():
    r = c.post("/api/analyze", json={"decision_id": "claims-api-compute", "explain": True}).json()
    assert r["summary"]["tier"] == "offline" and r["recommendation"] in {o["id"] for o in r["options"]}
    assert r["record"].startswith("# Decision record")


def test_unknown_decision_and_bad_custom_are_422():
    assert c.post("/api/analyze", json={"decision_id": "nope"}).status_code == 422
    assert c.post("/api/analyze", json={"decision": {"criteria": [], "options": []}}).status_code == 422


def test_radar_advance_blocked_then_cleared_by_patch():
    r = c.post("/api/radar/advance", json={"id": "agent-runtime"}).json()
    assert not r["ok"]
    r = c.post("/api/radar/advance", json={"id": "agent-runtime", "patch": {"owner": "A", "pilot_scope": "one team", "exit_criterion": "x"}}).json()
    assert r["ok"] and r["to"] == "trial"


def test_llm_reply_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Scores 99999 points.", "fallback", "small model"))
    r = c.post("/api/analyze", json={"decision_id": "landing-zone", "explain": True}).json()
    assert "reply rejected" in r["summary"]["label"] and "99999" not in r["summary"]["text"]
