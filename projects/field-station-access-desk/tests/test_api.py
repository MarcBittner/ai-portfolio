from fastapi.testclient import TestClient

from fieldaccess.api import app

c = TestClient(app)
RIDGE = "ridge-ground-station"


def test_guided_path():
    c.post("/api/reset")
    assert c.get("/health").json()["status"] == "ok"
    assert "Field station access desk" in c.get("/").text
    r = c.post("/api/request", json={"who": "tech-maya",
               "text": "Restart the uplink on the ridge ground station, FW-212"}).json()
    assert c.post(f"/api/request/{r['id']}/approve", json={"approver": "tech-maya"}).status_code == 409
    g = c.post(f"/api/request/{r['id']}/approve", json={"approver": "ops-jon"}).json()["grant"]
    c.post("/api/link", json={"station": RIDGE, "online": False})
    assert c.post("/api/use", json={"grant": g, "action": "restart-uplink"}).json()["ok"]
    assert c.post("/api/offboard", json={"who": "tech-maya"}).json()["exposure"]
    c.post("/api/use", json={"grant": g, "action": "push-config"})
    c.post("/api/advance", json={"minutes": 300})
    assert not c.post("/api/use", json={"grant": g, "action": "restart-uplink"}).json()["ok"]
    c.post("/api/link", json={"station": RIDGE, "online": True})
    assert c.get("/api/state").json()["alerts"]
    assert c.post("/api/evidence", json={}).json()["summary"]["text"]
    assert c.post(f"/api/tamper/{RIDGE}").json()["edited_copy"]["ok"] is False
    assert c.get("/api/eval").status_code == 200
