from fastapi.testclient import TestClient

from breadrows.app import app


def test_the_one_address_answers_for_each_way_and_refuses_others():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        for way in "ABC":
            body = client.post("/api/forecast", json={"way": way}).json()
            assert body["way"] == way and body["total"] == sum(s["loaves"] for s in body["shops"].values())
            assert body["check"]["both"]["wrong"] == 0
        assert client.post("/api/forecast", json={"way": "D"}).status_code == 422
        assert "Made-up bakeries and sales. Nothing is connected to a real system." in client.get("/").text
