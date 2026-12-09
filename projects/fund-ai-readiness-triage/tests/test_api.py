from fastapi.testclient import TestClient

from readiness_desk import firms, llm
from readiness_desk.api import app

client = TestClient(app)
HEDGE = {"answers": firms.FIRMS["hedge"]["answers"], "memo": firms.FIRMS["hedge"]["memo"]}


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "fund-ai-readiness-triage" in client.get("/").text


def test_no_gateway_is_said_out_loud(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    out = client.post("/api/triage", json=HEDGE).json()
    assert out["model"]["ran"] is False and "rules only" in out["model"]["note"]
    assert len(out["cases"]) == 5


def test_gate():
    def decide(case, reason=""):
        return client.post("/api/decide", json={**HEDGE, "case_id": case, "decision": "approve",
                                                 "reason": reason})
    assert decide("U1").status_code == 200
    assert decide("U2").status_code == 409
    assert decide("U2", "pilot with synthetic notes only").json()["override"] is True
    assert decide("U5", "the partner insists on it").status_code == 409


def test_roadmap_keeps_a_model_raise():
    raised = [{"data": "mnpi", "action": "draft"}]
    out = client.post("/api/roadmap", json={**HEDGE, "model": False, "cases": raised}).json()
    assert out["pilots"] == 0


def test_vendor_and_eval():
    terms = {"terms": "We never train on your data at all.", "model": False}
    assert client.post("/api/vendors/review", json=terms).json()["overall"] == "FAIL"
    assert client.get("/api/eval").json()["total"] == 16


def test_gate_enforces_a_model_raise():
    body = {**HEDGE, "case_id": "U1", "decision": "approve",
            "cases": [{"data": "mnpi", "action": "act"}]}
    assert "ask first" in client.post("/api/decide", json=body).json()["detail"]
