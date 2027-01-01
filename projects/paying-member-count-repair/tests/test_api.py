import json

from fastapi.testclient import TestClient

from memberdesk.api import app


def test_the_page_and_its_data_are_served():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert "Show me why they differ" in client.get("/").text
        first = client.get("/api/view").json()
        assert len({f["value"] for f in first["figures"]}) == 3
        assert "by_user" not in json.dumps(first)
        assert client.get("/api/view?repair=other").status_code == 422
        assert client.get("/api/view?repair=source").json()["walk"]["steps"] == []
        assert client.get("/api/view").json() == first


def test_the_three_planted_leaks_are_held_back():
    with TestClient(app) as client:
        leaks = client.get("/api/view").json()["leaks"]
        assert len(leaks["planted"]) == 3 and leaks["got_through"] == 0
        assert {leak["analyst_sees"] for leak in leaks["planted"]} == {"document page"}
