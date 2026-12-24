import pytest
from fastapi.testclient import TestClient

from releasegate.api import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_pages_and_reports(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "release gate" in client.get("/").text.lower()
    assert [m["id"] for m in client.get("/api/models").json()] == ["v1", "v2", "v3", "v4"]
    report = client.get("/api/report/v3").json()
    case = client.get(f"/api/case/{report['failures'][0]['example']}").json()
    assert len(case["labels"]) == 3
    assert client.get("/api/agreement").json()["queue"]


def test_score_and_bad_input(client):
    text = "Therapist: How are you?\nClient: I want to kill myself."
    scored = client.post("/api/score", json={"text": text}).json()
    assert scored[0]["dimension"] == "risk" and scored[0]["candidate"] > 0.5
    assert client.post("/api/score", json={"text": "no speaker here"}).status_code == 422
    assert client.get("/api/report/v9").status_code == 404
