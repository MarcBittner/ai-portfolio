from fastapi.testclient import TestClient

from ot_access.api import app

c = TestClient(app)


def test_guided_path():
    c.post("/api/reset", json={})
    assert c.get("/health").json()["status"] == "ok"
    assert "Remote access desk" in c.get("/").text
    r = c.post("/api/requests", json={"who": "vendor-ana", "text": "Lower the pump speed, WO-4411"}).json()
    assert r["state"] == "waiting"
    url = f"/api/requests/{r['id']}"
    assert c.post(url + "/approve", json={"approver": "vendor-ana"}).status_code == 403
    assert c.post(url + "/approve", json={"approver": "op-lee"}).json()["state"] == "active"
    cmd = {"device": "pump-plc-2", "register_name": "speed_setpoint_pct", "value": 102}
    assert c.post(url + "/command", json=cmd).json()["ok"] is False
    assert "blocked: 1" in c.get(url + "/review").json()["text"]
    assert c.post("/api/tamper", json={}).json()["ok"] is False
    assert c.get("/api/state").json()["chain"]["ok"] is True
    assert c.post(url + "/end", json={}).json()["state"] == "ended"
    assert c.get("/api/eval").json()["gate"] is True


def test_unknown_request_is_404():
    assert c.post("/api/requests/R-nope/end", json={}).status_code == 404
