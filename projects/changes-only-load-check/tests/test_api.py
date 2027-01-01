from fastapi.testclient import TestClient

from changeload.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Run both ways" in client.get("/").text


def test_start_and_run():
    start = client.get("/api/start").json()
    assert [n["key"] for n in start["nights"]] == ["normal", "late", "deleted", "twice"]
    assert [r["key"] for r in start["readers"]] == ["firm", "plant", "finance"]
    result = client.post("/api/run", json={"night": "late", "reader": "finance"}).json()
    assert result["equal"] and result["load"] is None


def test_anything_but_the_listed_nights_and_readers_is_refused():
    for body in ({"night": "x", "reader": "firm"}, {"night": "late", "reader": "x"}, {}):
        assert client.post("/api/run", json=body).status_code == 422
