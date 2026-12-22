from fastapi.testclient import TestClient

from loginwatch.api import app


def test_promote_refuse_and_reset():
    c = TestClient(app)
    c.post("/api/reset")
    assert c.post("/api/rules/app_attestation", json={"mode": "block"}).status_code == 409
    assert c.post("/api/rules/app_attestation", json={"mode": "challenge"}).status_code == 200
    r = c.post("/api/rules/app_attestation", json={"mode": "block"})
    assert r.status_code == 409 and "lock out" in r.json()["detail"]
    state = c.post("/api/reset").json()
    assert {x["mode"] for x in state["rules"]} == {"monitor"}


def test_finding_step_and_gate_fix():
    c = TestClient(app)
    c.post("/api/reset")
    assert c.post("/api/findings/BB-198", json={"action": "pass"}).status_code == 200
    assert c.post("/api/findings/BB-198", json={"action": "pass"}).status_code == 409
    assert c.post("/api/gate/fix").json()["gate"]["missing"] == []
