import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from rxdesk import db
from rxdesk.api import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")


@pytest.fixture
def client():
    db.reset()
    return TestClient(app)


def test_queue_puts_the_highest_risk_first(client):
    q = client.get("/api/queue").json()
    assert q[0]["patient"] == "Harold Vance" and q[0]["check"] == "high"
    assert q[-1]["check"] == "clear"


def test_high_risk_release_needs_a_reason(client):
    r = client.post("/api/prescriptions/1/decision", json={"action": "released"})
    assert r.status_code == 422


def test_hold_saves_note_and_audit_once(client):
    draft = client.post("/api/prescriptions/1/draft", json={}).json()
    body = {"action": "held", "reason": "Call the prescriber about alprazolam",
            "note": [{"text": s["text"], "cites": s["cites"]} for s in draft["sentences"]]}
    r = client.post("/api/prescriptions/1/decision", json=body)
    assert r.status_code == 200 and [a["action"] for a in r.json()["audit"]] == ["held", "note saved"]
    assert client.post("/api/prescriptions/1/decision", json=body).status_code == 409


def test_planted_sentence_is_flagged_and_cannot_be_saved(client):
    draft = client.post("/api/prescriptions/1/draft", json={"plant_error": True}).json()
    assert [s["ok"] for s in draft["sentences"]].count(False) == 1
    note = [{"text": s["text"], "cites": s["cites"]} for s in draft["sentences"]]
    r = client.post("/api/prescriptions/1/decision",
                    json={"action": "held", "reason": "Call the prescriber first", "note": note})
    assert r.status_code == 422 and "fentanyl" in r.json()["detail"]
    assert client.get("/api/prescriptions/1").json()["rx"]["status"] == "waiting"


def test_audit_log_cannot_be_changed(client):
    client.post("/api/prescriptions/4/decision", json={"action": "released"})
    with pytest.raises(psycopg.errors.RaiseException), db.connect() as c:
        c.execute("DELETE FROM audit")


def test_health_and_headers(client):
    r = client.get("/health")
    assert r.json()["status"] == "ok" and r.headers["x-frame-options"] == "DENY"
    assert client.get("/api/prescriptions/99").status_code == 404
