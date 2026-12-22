from fastapi.testclient import TestClient

from repeatpage.app import app

client = TestClient(app)


def test_health_and_first_screen():
    assert client.get("/health").json() == {"ok": True}
    assert "keep coming back" in client.get("/").text


def test_replay_and_detail():
    assert client.post("/api/replay", json={"fixes": ["door"]}).json()["totals"]["fixed"] == 5
    assert "ports/cycle" in client.get("/api/pages/door").json()["fix_text"]


def test_bad_requests():
    assert client.post("/api/replay", json={"fixes": ["x"]}).status_code == 404
    assert client.get("/api/pages/x").status_code == 404
    assert client.post("/api/plan", json={"ids": ["x"]}).status_code == 404


def test_settings_do_not_leak_the_change_before_a_plan():
    assert all("change" not in s for s in client.get("/api/settings").json())
