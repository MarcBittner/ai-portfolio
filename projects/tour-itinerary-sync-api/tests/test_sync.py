import pytest
from fastapi.testclient import TestClient

from tour_sync.app import create_app


@pytest.fixture()
def c():
    return TestClient(create_app())


def test_stale_revision_is_refused_with_current_row(c):
    assert c.patch("/api/person/2", json={"rev": 1, "fields": {"role": "A"}}).status_code == 200
    r = c.patch("/api/person/2", json={"rev": 1, "fields": {"role": "B"}})
    assert r.status_code == 409 and r.json()["current"]["role"] == "A"


def test_client_pulls_only_changes_after_its_cursor(c):
    first = c.post("/api/clients/ios/sync").json()
    assert first["pulled"] > 0
    assert c.post("/api/clients/ios/sync").json()["pulled"] == 0
    c.patch("/api/leg/1", json={"rev": 1, "fields": {"status": "boarded"}})
    again = c.post("/api/clients/ios/sync").json()
    assert again["pulled"] == 1
    assert next(x for x in again["legs"] if x["id"] == 1)["status"] == "boarded"


def test_feed_events_apply_once_and_reach_clients(c):
    c.post("/api/clients/ios/sync")
    first = c.post("/api/integrations/flights/poll").json()["results"]
    assert {r["result"] for r in first} >= {"applied", "no-booking-for-flight", "informational"}
    second = c.post("/api/integrations/flights/poll").json()["results"]
    assert all(r["result"] == "duplicate-ignored" for r in second)
    legs = c.post("/api/clients/ios/sync").json()["legs"]
    assert {x["status"] for x in legs if x["flight"] == "AC 0734"} == {"cancelled"}


def test_reconcile_flags_time_mismatch_then_cancellation(c):
    before = {f["issue"] for f in c.get("/api/tours/1/reconcile").json()["findings"]}
    assert "departure-time-mismatch" in before
    c.post("/api/integrations/flights/poll")
    after = {f["issue"] for f in c.get("/api/tours/1/reconcile").json()["findings"]}
    assert "departure-time-mismatch" not in after and "cancelled-needs-rebooking" in after


def test_unknown_field_is_rejected(c):
    assert c.patch("/api/person/1", json={"rev": 1, "fields": {"tour_id": "9"}}).status_code == 422


def test_reset_restores_seed_and_clears_client_cursors(c):
    c.post("/api/clients/ios/sync")
    c.post("/api/integrations/flights/poll")
    assert c.post("/api/reset").json() == {"reset": True}
    assert c.get("/api/tours/1").json()["legs"][0]["status"] == "booked"
    assert c.post("/api/clients/ios/sync").json()["pulled"] > 0
    assert {r["result"] for r in c.post("/api/integrations/flights/poll").json()["results"]} != {
        "duplicate-ignored"}
