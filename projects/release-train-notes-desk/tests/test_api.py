from fastapi.testclient import TestClient

from relnotes.api import app

client = TestClient(app)


def test_guided_path_ends_published_and_locked():
    client.post("/api/reset")
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/releases/27.1/publish").status_code == 409
    for fid in ("HUB-107", "HUB-109"):
        assert client.post(f"/api/features/{fid}/move").status_code == 200
    board = client.post("/api/features/HUB-104/checks/ux").json()
    assert board["releases"][0]["verdict"] == "Go"
    board = client.post("/api/releases/27.1/publish").json()
    assert "Scheduled reports now arrive once. (HUB-112)" in board["releases"][0]["published"]["notes"]
    assert client.post("/api/features/HUB-101/move").status_code == 409


def test_sign_off_needs_a_finished_build():
    client.post("/api/reset")
    assert client.post("/api/features/HUB-107/checks/tests").status_code == 409
    assert client.post("/api/features/HUB-107/checks/nope").status_code == 404


def test_page_is_served():
    assert "Release train notes desk" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
