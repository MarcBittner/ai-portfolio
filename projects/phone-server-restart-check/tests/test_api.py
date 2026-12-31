import pytest
from fastapi.testclient import TestClient

from restartcheck.api import app

client = TestClient(app)


def post(**body):
    return client.post("/api/check", json=body)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Reset sample data" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_fleet_carries_the_dated_price_source():
    f = client.get("/api/fleet").json()
    assert f["price"]["per_hour"] == 0.338 and f["price"]["url"].startswith("https://prices.azure.com/")
    assert f["price"]["read"] == "2026-12-31"
    assert len(f["week"]) == 168 and len(f["starts"]) == 24


def test_check_answers_and_keeps_nothing_between_visitors():
    a = post(at_once=8, start=2).json()
    post(at_once=8, start=3, rent=True)
    assert post(at_once=8, start=2).json() == a


@pytest.mark.parametrize("body", [{"at_once": 0, "start": 2}, {"at_once": 25, "start": 2},
                                  {"at_once": 8, "start": 24}, {"at_once": "8; ls", "start": 2}, {}])
def test_bad_plans_are_refused(body):
    assert client.post("/api/check", json=body).status_code == 422
