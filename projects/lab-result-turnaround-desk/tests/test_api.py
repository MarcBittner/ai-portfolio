import os

import pytest
from fastapi.testclient import TestClient

from labdesk import db
from labdesk.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")
DOCTOR, NURSE = {"who": "Dr. Ames"}, {"who": "Sam (nurse)"}


@pytest.fixture
def client():
    db.reset()
    return TestClient(app)


def queue(client):
    return {r["message_id"]: r for r in client.get("/api/board").json()["queue"]}


def test_receive_files_ignores_and_holds(client):
    outcomes = [o["outcome"] for o in client.post("/api/receive").json()]
    assert outcomes == ["filed to chart", "filed to chart", "duplicate, ignored", "held: birth date does not match"]
    assert [o["outcome"] for o in client.post("/api/receive").json()] == ["duplicate, ignored"] * 4
    assert queue(client)["L2-5403"]["status"] == "held"


def test_sign_off_comes_before_the_patient_is_told(client):
    rid = queue(client)["L1-7001"]["id"]
    send = {**NURSE, "message": "Your results are back."}
    assert client.post(f"/api/results/{rid}/send", json=send).status_code == 409
    assert client.post(f"/api/results/{rid}/sign", json=NURSE).status_code == 403
    assert client.post(f"/api/results/{rid}/sign", json=DOCTOR).status_code == 200
    before = client.get("/api/board").json()["stats"]["told"]
    assert client.post(f"/api/results/{rid}/send", json=send).json()["status"] == "patient told"
    assert client.get("/api/board").json()["stats"]["told"] == before + 1


def test_critical_value_needs_a_phone_call_and_access_is_logged(client):
    client.post("/api/receive")
    rid = queue(client)["L1-7101"]["id"]
    client.post(f"/api/results/{rid}/open", json=DOCTOR)
    client.post(f"/api/results/{rid}/sign", json=DOCTOR)
    send = {**NURSE, "message": "Please book a visit."}
    assert client.post(f"/api/results/{rid}/send", json=send).status_code == 409
    assert client.post(f"/api/results/{rid}/send", json={**send, "phoned": True}).status_code == 200
    assert [e["action"] for e in client.get("/api/board").json()["log"]] == [
        "told patient after phoning", "signed off", "opened"]


def test_clinic_range_changes_the_flag(client):
    assert queue(client)["L1-7001"]["level"] == "outside clinic range"
    client.put("/api/ranges/TSH", json={"clinic_low": 0.5, "clinic_high": 4.0})
    client.put("/api/ranges/Ferritin", json={"clinic_low": 20, "clinic_high": 120})
    assert queue(client)["L1-7001"]["level"] == "in range"
