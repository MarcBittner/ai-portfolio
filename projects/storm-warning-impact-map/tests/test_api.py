import os

import pytest
from fastapi.testclient import TestClient

from stormdesk.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL with PostGIS")


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def step(client, n):
    for _ in range(n):
        state = client.post("/api/feed/next").json()
    return state


def test_feed_quarantines_bad_messages(client):
    state = step(client, 4)
    assert state["time"] == "15:00"
    reasons = " ".join(r["reason"] for r in state["rejected"])
    assert "outside 0 to 60" in reasons and "stale" in reasons and "unknown gauge" in reasons
    assert [g["stage"] for g in state["gauges"]][:2] == [14.6, 17.5]


def test_flood_suggestion_and_impact(client):
    assert client.get("/api/suggest", params={"hazard": "flood"}).json()["ring"] is None
    step(client, 2)
    ring = client.get("/api/suggest", params={"hazard": "flood"}).json()["ring"]
    hit = client.post("/api/impact", json={"hazard": "flood", "ring": ring}).json()
    assert "Carver General Hospital" in [s["name"] for s in hit["sites"]]
    assert "Fairlie Medical Center" not in [s["name"] for s in hit["sites"]]
    assert 0 < hit["people"] < 250_000


def test_population_is_weighted_by_area(client):
    half_of_alder = [[-96.0, 38.6], [-95.775, 38.6], [-95.775, 39.0], [-96.0, 39.0]]
    hit = client.post("/api/impact", json={"hazard": "flood", "ring": half_of_alder}).json()
    alder = next(c for c in hit["counties"] if c["name"] == "Alder")
    assert alder["people"] == pytest.approx(9200, rel=0.02)


def test_storm_arrival_times_are_ordered(client):
    step(client, 2)
    ring = client.get("/api/suggest", params={"hazard": "storm"}).json()["ring"]
    hit = client.post("/api/impact", json={"hazard": "storm", "ring": ring}).json()
    minutes = [s["arrives_min"] for s in hit["sites"]]
    assert minutes and minutes == sorted(minutes)


@pytest.mark.parametrize("ring, message", [
    ([[-95.5, 39.0], [-95.3, 39.2], [-95.3, 39.0], [-95.5, 39.2]], "cross"),
    ([[-80.0, 30.0], [-79.9, 30.0], [-79.9, 30.1]], "outside"),
    ([[-96.0, 38.6], [-94.65, 38.6], [-94.65, 39.4], [-96.0, 39.4]], "limit"),
])
def test_bad_areas_are_refused(client, ring, message):
    response = client.post("/api/impact", json={"hazard": "flood", "ring": ring})
    assert response.status_code == 422 and message in response.json()["detail"]


def test_issue_duplicate_cancel_and_feed(client):
    ring = [[-95.5, 39.0], [-95.2, 39.0], [-95.2, 39.2], [-95.5, 39.2]]
    body = {"hazard": "flood", "ring": ring, "minutes": 30}
    assert client.post("/api/warnings", json=body).status_code == 201
    assert client.post("/api/warnings", json=body).status_code == 409
    feed = client.get("/api/warnings.geojson").json()
    assert len(feed["features"]) == 1
    wid = feed["features"][0]["id"]
    assert client.post(f"/api/warnings/{wid}/cancel").json()["warnings"][0]["status"] == "cancelled"
    assert client.get("/api/warnings.geojson").json()["features"] == []
    client.post("/api/warnings", json=body)
    assert step(client, 2)["warnings"][0]["status"] == "expired"
