from fastapi.testclient import TestClient

from bpmndesk.api import app
from bpmndesk.cases import SAMPLES

c = TestClient(app)
T = SAMPLES["claim"]


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "BPMN" in c.get("/").text


def test_generate_and_reject():
    r = c.post("/api/generate", json={"text": T}).json()
    assert r["ok"] and "<svg" in r["svg"] and r["facts"]["tasks"] == 4
    assert not c.post("/api/generate", json={"text": SAMPLES["vague"]}).json()["ok"]


def test_explain_offline_is_labelled_template():
    r = c.post("/api/explain", json={"text": T, "audience": "business"}).json()
    assert r["source"] == "template" and r["tier"] == "offline"


def test_incident_patch_cycle_with_audit():
    sid = "test-cycle"
    c.post(f"/api/session/{sid}/reset")
    body = {"text": T, "case": "small", "fault": "soft_error", "sid": sid}
    r = c.post("/api/run", json=body).json()
    assert r["status"] == "incident" and r["diagnosis"]["class"] == "soft_error_200"
    d = c.post("/api/patch/decide", json={"sid": sid, "action": "approve"}).json()
    assert d["audit"][0]["action"] == "approve" and d["playbook"]
    assert c.post("/api/run", json=body).json()["status"] == "completed"
    assert c.post("/api/patch/decide", json={"sid": sid, "action": "approve"}).status_code == 409


def test_reject_leaves_config():
    sid = "test-reject"
    c.post(f"/api/session/{sid}/reset")
    c.post("/api/run", json={"text": T, "case": "small", "fault": "slow", "sid": sid})
    c.post("/api/patch/decide", json={"sid": sid, "action": "reject"})
    assert c.post("/api/run", json={"text": T, "case": "small", "fault": "slow", "sid": sid}).json()["status"] == "incident"


def test_bad_input_422():
    assert c.post("/api/run", json={"text": SAMPLES["vague"], "case": "small", "fault": "none", "sid": "abcd"}).status_code == 422
