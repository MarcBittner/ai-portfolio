from fastapi.testclient import TestClient

from launch_desk.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Wellness launch decision desk" in c.get("/").text


def test_list_and_detail():
    fs = c.get("/api/features").json()["features"]
    assert [f["verdict"] for f in fs] == ["ship", "hold", "iterate", "iterate"]
    assert c.get("/api/features/F1").json()["can_launch"] is True
    assert c.get("/api/features/F9").status_code == 404


def test_checklist_what_if_does_not_persist():
    r = c.post("/api/features/F1/checklist/rollback", json={"done": False}).json()
    assert r["can_launch"] is False and r["rollout"][0]["stage"] == "blocked"
    assert c.get("/api/features/F1").json()["can_launch"] is True
    assert c.post("/api/features/F1/checklist/nope", json={"done": True}).status_code == 404
