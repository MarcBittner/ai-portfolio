import os

import pytest
from fastapi.testclient import TestClient

from yarddesk.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_bad_rows_are_held_back_with_a_reason(client):
    reasons = {q["reason"] for q in client.get("/api/state").json()["quarantine"]}
    assert reasons == {
        "check digit does not match the container number", "yard position is missing or unreadable",
        "pickup time is not in a known format", "container is not in the yard inventory",
        "replaced by a later rebooking",
    }


def test_accepting_every_job_reduces_gate_rehandles(client):
    state = client.get("/api/state").json()
    start = state["outlook"]
    assert start["no_action"] == start["with_plan"] > 0
    while open_jobs := [j for j in state["jobs"] if j["moves"]]:
        state = client.post(f"/api/jobs/{open_jobs[0]['container']}/accept", json={}).json()
    assert state["outlook"]["with_plan"] < start["no_action"]
    assert state["outlook"]["night_moves"] > 0


def test_skip_needs_a_listed_reason_and_closes_the_job(client):
    number = client.get("/api/state").json()["jobs"][0]["container"]
    assert client.post(f"/api/jobs/{number}/skip", json={"reason": "no"}).status_code == 422
    state = client.post(f"/api/jobs/{number}/skip", json={"reason": "No crane free tonight"}).json()
    assert number not in [j["container"] for j in state["jobs"]]
    assert client.post(f"/api/jobs/{number}/accept", json={}).status_code == 409


def test_new_rows_go_through_the_same_checks(client):
    before = client.get("/api/state").json()
    number = before["jobs"][0]["container"]
    state = client.post("/api/feed", json={"rows": f"{number}, 2026-12-22 05:30, Night Run\nABC, x, y"}).json()
    assert state["jobs"][0]["pickup"] == "05:30"
    assert len(state["quarantine"]) == len(before["quarantine"]) + 2
