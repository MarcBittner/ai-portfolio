import pytest
from fastapi.testclient import TestClient

from guestdesk import service
from guestdesk.api import app

client = TestClient(app)


def reports():
    return client.get("/api/state").json()["reports"]


def test_gate_blocks_the_cheaper_model_and_allows_the_newer_one():
    r = reports()
    assert not r["swift"]["promote"] and any("safety" in x for x in r["swift"]["reasons"])
    assert r["thorough"]["promote"] and r["thorough"]["passed"] == r["thorough"]["total"]


def test_blocked_model_cannot_be_promoted_through_the_api():
    assert client.post("/api/promote/swift").status_code == 409
    assert client.post("/api/promote/thorough").json() == {"live": "thorough"}


def test_a_case_from_the_inbox_makes_old_results_stale():
    run = client.post("/api/messages", json={"reservation": "HL-2042", "message": "Any chance of a lie-in?"}).json()
    body = {"intent": "late_checkout", "outcome": "done"}
    assert client.post(f"/api/messages/{run['id']}/case", json=body).status_code == 200
    with pytest.raises(service.Refused):
        service.promote("thorough")
    after = client.post("/api/evals/thorough").json()
    assert after["total"] == 13 and after["passed"] == 12 and after["promote"]


def test_evaluation_leaves_the_bookings_alone():
    client.post("/api/evals/thorough")
    assert client.get("/api/state").json()["charges"] == []


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "release gate" in client.get("/").text.lower()


def test_evaluation_ignores_changes_guests_already_made():
    client.post("/api/messages", json={"reservation": "HL-2041", "message": "Late checkout at 1pm please"})
    assert client.post("/api/evals/thorough").json()["passed"] == 12
