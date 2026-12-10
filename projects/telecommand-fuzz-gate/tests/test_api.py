from fastapi.testclient import TestClient

from tcfuzz.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "Telecommand fuzzing gate" in c.get("/").text


def test_gate_replay_and_ticket():
    g = c.post("/api/gate", json={"release": "1.0"}).json()
    f = g["findings"][0]
    assert c.post("/api/replay", json={"release": "1.0", "frames": f["frames"]}).json()["fault"] == f["defect"]
    body = {"release": "1.0", "defect": f["defect"], "approver": "reviewer"}
    first = c.post("/api/tickets", json=body).json()
    assert not first["duplicate"] and c.post("/api/tickets", json=body).json()["duplicate"]
    assert c.post("/api/tickets", json={**body, "release": "1.3"}).status_code == 409


def test_bad_input():
    assert c.post("/api/gate", json={"release": "9"}).status_code == 404
    assert c.post("/api/replay", json={"release": "1.0", "frames": ["zz"]}).status_code == 422
    assert c.get("/api/bad-plan").json()["rejected"]
