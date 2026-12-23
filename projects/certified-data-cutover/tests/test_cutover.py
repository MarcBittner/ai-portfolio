import pytest
from fastapi.testclient import TestClient

from cutover.api import app, store


@pytest.fixture()
def client():
    store.reset()
    return TestClient(app)


def parity(client, rid):
    return client.post(f"/api/reports/{rid}/parity").json()["result"]


def pairs(client):
    return client.get("/api/state").json()["pairs"]


def test_revenue_matches_from_the_start(client):
    assert parity(client, "revenue") == "passed"


def test_duplicates_break_parity_until_merged(client):
    assert parity(client, "rentals").startswith("failed")
    assert client.post("/api/reports/rentals/certify").status_code == 409
    for p in pairs(client):
        if "DIFFERENT" in p["reason"]:
            assert client.post(f"/api/pairs/{p['id']}/merge").status_code == 409
            client.post(f"/api/pairs/{p['id']}/separate")
        else:
            assert client.post(f"/api/pairs/{p['id']}/merge").status_code == 200
    assert parity(client, "rentals") == "passed"
    assert client.post("/api/reports/rentals/retire").status_code == 409
    assert client.post("/api/reports/rentals/certify").status_code == 200
    assert client.post("/api/reports/rentals/retire").status_code == 200


def test_repeated_load_breaks_wear_parity(client):
    assert parity(client, "wear").startswith("failed")
    assert client.post("/api/wear/dedupe").json()["removed"] == 12
    assert parity(client, "wear") == "passed"


def test_publish_gate(client):
    blocked = client.post("/api/submission/publish")
    assert blocked.status_code == 409 and "certified model" in blocked.json()["detail"]
    assert client.post("/api/submission/fix").status_code == 409
    client.post("/api/wear/dedupe")
    parity(client, "wear")
    client.post("/api/reports/wear/certify")
    assert client.post("/api/submission/fix").status_code == 200
    assert client.post("/api/submission/publish").json()["submission"]["published"]


def test_quality_scores_and_evidence(client):
    state = client.get("/api/state").json()
    scores = {q["domain"]: q for q in state["quality"]}
    assert not scores["Clinic account"]["ok"] and not scores["Wear reading"]["ok"]
    assert scores["Rental order"]["ok"]
    assert state["log"][-1]["action"] == "Sample data loaded"


def test_unknown_and_health(client):
    assert client.post("/api/reports/nope/parity").status_code == 404
    assert client.get("/health").json() == {"ok": True}
    assert "Certified data cutover" in client.get("/").text
