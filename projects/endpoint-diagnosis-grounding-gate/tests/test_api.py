from fastapi.testclient import TestClient

from endpoint_diagnosis_grounding_gate.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Does the assistant's diagnosis hold up" in c.get("/").text


def test_diagnose_then_act_with_approval():
    d = c.post("/api/diagnose", json={"device_id": "d-badge-21", "question": "reader drops offline"}).json()
    assert d["proposal"]["action"] == "reboot_device" and d["proposal"]["verdict"] == "needs_approval"
    body = {"device_id": "d-badge-21", "action": "reboot_device", "approvers": []}
    assert c.post("/api/act", json=body).status_code == 409
    body["approvers"] = ["alice"]
    assert c.post("/api/act", json=body).status_code == 200
    assert c.get("/api/audit").json()["chain"]["ok"]


def test_denied_action_and_unknown_release():
    r = c.post("/api/act", json={"device_id": "d-codec-07", "action": "reboot_device", "approvers": ["a", "b"]})
    assert r.status_code == 403
    assert c.post("/api/diagnose", json={"device_id": "d-codec-12", "question": "q", "release": "x"}).status_code == 404
