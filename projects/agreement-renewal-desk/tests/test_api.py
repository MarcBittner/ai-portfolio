import pytest
from fastapi.testclient import TestClient

from renewaldesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    client.post("/api/reset")


def row(key):
    return next(a for a in client.get("/api/territory").json()["accounts"] if a["id"] == key)


def test_most_urgent_account_is_first():
    assert client.get("/api/territory").json()["accounts"][0]["id"] == "harbor"


def test_rollout_waves_clear_the_rescue():
    before = client.get("/api/territory").json()["at_risk"]
    for _ in range(3):
        client.post("/api/accounts/harbor/rollout")
    assert row("harbor")["play"]["name"] == "Renew"
    assert client.get("/api/territory").json()["at_risk"] < before


def test_stage_changes_the_forecast():
    before = client.get("/api/territory").json()["forecast"]["weighted"]
    after = client.put("/api/pipeline/harbor", json={"stage": "Propose"}).json()["forecast"]["weighted"]
    assert after == before + 229_200


def test_bad_input_is_refused():
    assert client.get("/api/accounts/nobody").status_code == 404
    assert client.get("/api/accounts/harbor?term=4").status_code == 422
    assert client.put("/api/pipeline/harbor", json={"stage": "Won"}).status_code == 422


def test_page_loads():
    assert "renewals are at risk" in client.get("/").text
