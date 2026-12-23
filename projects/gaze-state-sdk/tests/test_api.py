import pytest
from fastapi.testclient import TestClient

from gazestate.api import app

client = TestClient(app)
BODY = {"samples": [{"t_ms": i * 8, "x_deg": 0, "y_deg": 0} for i in range(240)]}


def call(name, body=BODY):
    token = client.post("/v1/token", json={"client": name}).json()["access_token"]
    return client.post("/v1/sessions/analyze", json=body, headers={"authorization": f"Bearer {token}"})


@pytest.mark.parametrize("name,status", [
    ("research-app", 200), ("readonly-dashboard", 403), ("expired-token", 401),
])
def test_scope_and_expiry(name, status):
    assert call(name).status_code == status


def test_no_token_or_forged_token_is_refused():
    assert client.post("/v1/sessions/analyze", json=BODY).status_code == 401
    bad = {"authorization": "Bearer not.a.token"}
    assert client.post("/v1/sessions/analyze", json=BODY, headers=bad).status_code == 401


def test_out_of_order_samples_are_a_422():
    body = {"samples": [{"t_ms": 8}, {"t_ms": 0}]}
    assert call("research-app", body).status_code == 422


def test_pages_and_recordings():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Eye-tracking state at the edge" in client.get("/").text
    assert client.get("/v1/recordings/nope").status_code == 404
    assert client.get("/v1/recordings/webcam").json()["samples"] == 300
