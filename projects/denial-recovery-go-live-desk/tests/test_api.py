import pytest
from fastapi.testclient import TestClient

from golive.api import app


@pytest.fixture
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c


def northgate(client):
    return next(a for a in client.get("/api/book").json()["accounts"] if a["key"] == "northgate")


def test_pages_load(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "go-live desk" in client.get("/").text
    assert client.get("/app.js").status_code == 200


def test_unblocking_a_deployment_end_to_end(client):
    client.post("/api/claims/match", json={"strip_zeros": True, "drop_prefix": True})
    assert northgate(client)["stage"] == "Claim mapping"
    assert "not in the claims export" in client.post("/api/claims/request-missing").json()["message"]
    assert client.post("/api/claims/request-missing").status_code == 409
    assert northgate(client)["stage"] == "Client data"
    client.post("/api/accounts/northgate/requests/ng-missing/receive")
    assert northgate(client)["stage"] == "Go-live readiness"
    client.post("/api/accounts/northgate/requests/ng-train/receive")
    assert northgate(client)["stage"] == "Ready to go live"


def test_bad_input_is_refused(client):
    assert client.get("/api/team?pay_on=seats").status_code == 422
    assert client.post("/api/playbook", json={"match_bar": 5}).status_code == 422
    assert client.post("/api/accounts/nobody/requests/x/receive").status_code == 404
