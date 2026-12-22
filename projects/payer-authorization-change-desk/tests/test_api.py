import os

import pytest
from fastapi.testclient import TestClient

from authdesk.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def states(client):
    return {r["id"]: r["state"] for r in client.get("/api/state").json()["worklist"]}


def test_worklist_names_every_blocker(client):
    assert set(states(client).values()) == {
        "Ready", "Pending at payer", "No units left", "Expires before visit", "Denied", "No authorization",
    }


def test_old_reader_quarantines_the_new_layout_and_changes_nothing(client):
    before = client.get("/api/v1/authorizations").json()
    assert client.post("/api/feed", json={"adapter": False}).json()["quarantined"] == 6
    assert client.get("/api/v1/authorizations").json() == before


def test_adapter_applies_good_rows_once_and_keeps_bad_ones(client):
    client.post("/api/feed", json={"adapter": False})
    first = client.post("/api/feed", json={"adapter": True}).json()
    assert first == {"added": 1, "updated": 3, "unchanged": 0, "quarantined": 2}
    again = client.post("/api/feed", json={"adapter": True}).json()
    assert again == {"added": 0, "updated": 0, "unchanged": 4, "quarantined": 2}
    reasons = " ".join(q["reason"] for q in client.get("/api/state").json()["quarantine"])
    assert "VOIDED" in reasons and "M9999" in reasons
    assert states(client)[4] == "Ready"


@pytest.mark.parametrize("loaded_at", [0, 1, 2])
def test_consumers_see_the_same_answer_through_every_schema_step(client, loaded_at):
    def step(name):
        assert client.post(f"/api/schema/{name}").status_code == 200

    if loaded_at == 1:
        step("expand")
    elif loaded_at == 2:
        step("expand")
        step("backfill")
    client.post("/api/feed", json={"adapter": True})
    before = client.get("/api/v1/authorizations").json()
    if loaded_at == 0:
        step("expand")
    assert client.post("/api/schema/contract").status_code == 409
    while client.get("/api/state").json()["pending_backfill"]:
        step("backfill")
    step("contract")
    assert client.get("/api/v1/authorizations").json() == before


def test_opening_a_patient_is_logged(client):
    assert client.get("/api/visits/1").json()["patient"] == "Ada Alder"
    assert client.get("/api/state").json()["audit"][0]["action"] == "patient opened"
