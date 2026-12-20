import pytest
from designdesk.api import app
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    return TestClient(app)


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "security design" in client.get("/").text


def test_initiatives_and_analyze(client):
    assert len(client.get("/api/initiatives").json()) == 3
    r = client.post("/api/analyze", json={"initiative_id": "small-business-loan-portal"}).json()
    assert r["recommended"] == "shaped" and len(r["journey"]) == 5 and len(r["sensitivity"]) == 5


def test_unknown_and_out_of_range(client):
    assert client.post("/api/analyze", json={"initiative_id": "x"}).status_code == 404
    assert client.post("/api/analyze", json={"initiative_id": "instant-card-payout", "fraud_x": 99}).status_code == 422
