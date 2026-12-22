from datetime import date

import pytest
from fastapi.testclient import TestClient

from roidesk import ai, db
from roidesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def get(name):
    rid = client.get("/api/queue", params={"q": name}).json()["rows"][0]["id"]
    return client.get(f"/api/requests/{rid}").json()


def test_expired_authorization_and_unconfirmed_chart_block_release():
    r = get("Maria Alvarez")
    assert client.post(f"/api/requests/{r['id']}/release").status_code == 409
    r = client.post(f"/api/requests/{r['id']}/authorization", json={"names": []}).json()
    assert r["blockers"] == ["Patient chart not confirmed"]
    other = next(c for c in r["candidates"] if c["mrn"] == "NH-33902")
    assert client.post(f"/api/requests/{r['id']}/match", json={"chart_id": other["id"]}).status_code == 409
    best = r["candidates"][0]
    r = client.post(f"/api/requests/{r['id']}/match", json={"chart_id": best["id"]}).json()
    assert r["blockers"] == []
    r = client.post(f"/api/requests/{r['id']}/release").json()
    held = {w["title"]: w["reason"] for w in r["package"]["withheld"]}
    assert held["Psychotherapy session note"] == "Authorization does not name psychotherapy notes"
    assert "Addiction programme progress note" in held
    assert held["Emergency visit, earlier injury"] == "Outside the requested dates"
    again = client.post(f"/api/requests/{r['id']}/release").json()
    assert again["package"] == r["package"] and len(again["audit"]) == len(r["audit"])


def test_patient_access_includes_hiv_but_never_psychotherapy_notes():
    r = get("Theo Nakamura")
    r = client.post(f"/api/requests/{r['id']}/match", json={"chart_id": r["candidates"][0]["id"]}).json()
    held = {d["title"]: d["withheld"] for d in r["documents"]}
    assert held["HIV screening result"] == ""
    assert held["Psychotherapy session note"].startswith("Psychotherapy notes")
    assert r["clock"]["state"] == "overdue"


def test_named_category_is_released_to_the_provider():
    r = get("Walter Hughes")
    r = client.post(f"/api/requests/{r['id']}/match", json={"chart_id": r["candidates"][0]["id"]}).json()
    assert {d["title"]: d["withheld"] for d in r["documents"]}["Addiction programme discharge summary"] == ""


def test_retried_intake_creates_one_request():
    body = {"patient": "Nora Quill", "dob": "1990-01-01", "requester": "Self", "requester_type": "patient",
            "letter": "Please send me my lab results from 2025-01-01."}
    head = {"Idempotency-Key": "fax-000123"}
    a = client.post("/api/requests", json=body, headers=head).json()
    b = client.post("/api/requests", json=body, headers=head).json()
    assert a["created"] and not b["created"] and a["id"] == b["id"]


def test_queue_pages_without_repeats():
    first = client.get("/api/queue", params={"status": "Released"}).json()
    second = client.get("/api/queue", params={"status": "Released", "after": first["next"]}).json()
    ids = [r["id"] for r in first["rows"] + second["rows"]]
    assert len(set(ids)) == 50 and first["counts"]["released"] == db.BACKGROUND


def test_model_cannot_widen_the_request():
    letter = "Send lab results from 2025-01-01 to 2025-06-30."

    def chat(*_):
        reply = ('{"record_types":["Lab result","Billing record"],"special":["hiv"],'
                 '"from":"2025-01-01","to":"2026-01-01"}')
        return reply, "stub"

    out = ai.read_letter(letter, chat=chat)
    assert out["record_types"] == ["Lab result"] and out["special"] == [] and out["to"] is None
    assert len(out["dropped"]) == 3
    assert ai.valid_day("2025-02-30") is None and ai.valid_day("2025-01-01") == date(2025, 1, 1)
