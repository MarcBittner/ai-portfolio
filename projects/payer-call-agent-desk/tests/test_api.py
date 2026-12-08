from fastapi.testclient import TestClient

from payer_call.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "Payer call agent desk" in c.get("/").text


def test_scenarios_call_paste_eval():
    s = c.get("/api/scenarios").json()
    assert len(s["scenarios"]) == 12 and s["latency"]["budget_ms"] == 800
    r = c.post("/api/call", json={"scenario": "ce-elig-ssn"}).json()
    assert r["fields"]["coverage"] == "inactive" and r["asked_ssn"] and r["model"] is None
    p = c.post("/api/paste", json={"text": s["paste_sample"], "call_type": "claim_status"}).json()
    assert p["fields"]["status"] == "denied" and "[MEMBER_ID]" in p["redaction"]["text"]
    assert c.get("/api/eval").json()["gate"]["pass"] is True


def test_errors():
    assert c.post("/api/call", json={"scenario": "nope"}).status_code == 404
    assert c.post("/api/paste", json={"text": "x" * 20, "call_type": "bad"}).status_code == 422
    assert c.post("/api/paste", json={"text": "short", "call_type": "claim_status"}).status_code == 422
