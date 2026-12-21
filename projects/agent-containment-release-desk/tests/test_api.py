from fastapi.testclient import TestClient

from ops_desk.api import app

c = TestClient(app)


def test_health_and_overview():
    assert c.get("/health").json()["ok"]
    o = c.get("/api/overview").json()
    assert set(o["channels"]) == {"chat", "voice", "email"}


def test_release_flow():
    c.post("/api/reset")
    assert c.post("/api/changes/CH-2/release", json={}).status_code == 409
    r = c.post("/api/changes/CH-1/release", json={})
    assert r.status_code == 200 and r.json()["status"] == "released"


def test_case_flow():
    c.post("/api/reset")
    assert c.post("/api/cases/CD-201/decide", json={"approve": True}).status_code == 409
    assert c.post("/api/cases/CD-201/run", json={}).json()["steps"][-1]["who"] == "person"
    assert c.post("/api/cases/CD-201/decide", json={"approve": True}).json()["ok"]
    assert c.get("/").status_code == 200
