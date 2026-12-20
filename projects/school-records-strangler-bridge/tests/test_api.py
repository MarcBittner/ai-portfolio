from fastapi.testclient import TestClient

from strangler.api import app

c = TestClient(app)


def login(user):
    c.post("/api/reset")
    return {"X-Session": c.post("/api/login", json={"user": user}).json()["session"]}


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "Strangler" in c.get("/").text or "strangler" in c.get("/").text


def test_flow_legacy_shadow_modern_rollback():
    h = login("mr.gold")
    assert c.get("/api/students/S100/progress", headers=h).json()["served_by"] == "legacy"
    c.post("/api/routes/student.progress/mode", json={"mode": "shadow"})
    assert c.get("/api/students/S100/progress", headers=h).json()["shadow"]["access_difference"] is True
    c.post("/api/routes/student.progress/mode", json={"mode": "modern"})
    assert c.get("/api/students/S100/progress", headers=h).status_code == 403
    c.post("/api/routes/student.progress/mode", json={"mode": "legacy"})
    assert c.get("/api/students/S100/progress", headers=h).status_code == 200
    assert c.get("/api/audit").json()["total"] == 4


def test_bad_inputs():
    assert c.post("/api/login", json={"user": "x"}).status_code == 404
    assert c.post("/api/routes/zzz/mode", json={"mode": "modern"}).status_code == 400
    assert c.get("/api/claims").status_code == 401
    assert c.get("/api/students/S100/progress").status_code == 401
