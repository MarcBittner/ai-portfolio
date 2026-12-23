import pytest
from fastapi.testclient import TestClient

from claimdesk import db
from claimdesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    db.reset()


def board():
    return client.get("/api/board").json()


def file_id(insured):
    return next(f["id"] for f in board()["files"] if f["insured"] == insured)


def department():
    return board()["scorecards"][0]


def test_a_stage_cannot_close_without_its_document():
    i = file_id("Harbor Lane Bakery")
    r = client.post(f"/api/claims/{i}/advance")
    assert r.status_code == 409 and "Estimate is not on file" in r.json()["detail"]
    client.post(f"/api/claims/{i}/items/3")
    assert client.post(f"/api/claims/{i}/advance").json()["stage_name"] == "Submission"


def test_sending_the_package_inside_30_days_moves_the_scorecard():
    i = file_id("Harbor Lane Bakery")
    before = department()["submitted_30_pct"]
    for stage in (3, 4):
        client.post(f"/api/claims/{i}/items/{stage}")
        f = client.post(f"/api/claims/{i}/advance").json()
    assert f["stage_name"] == "Carrier review" and f["days_to_submit"] == 27
    assert department()["submitted_30_pct"] > before


def test_logging_a_call_clears_the_contact_check_and_raises_the_audit_score():
    i = file_id("Juniper Court HOA")
    before = department()["audit_45_pct"]
    f = client.post(f"/api/claims/{i}/contact", json={"kind": "client call", "note": "Walked through the offer"}).json()
    assert all(k["passed"] for k in f["checks"])
    assert department()["audit_45_pct"] > before


def test_findings_need_a_failed_check_and_land_on_the_backlog():
    i = file_id("Orchard Packing Co")
    assert client.post(f"/api/claims/{i}/findings", json={"check_key": "policy", "outcome": "system fix"}).status_code == 409
    client.post(f"/api/claims/{i}/findings", json={"check_key": "photos", "outcome": "system fix"})
    assert board()["backlog"] == [{"outcome": "system fix", "check_key": "photos", "files": 1, "refs": "CF-1024"}]


def test_one_set_of_numbers_in_cards_csv_and_preread():
    d = department()
    assert f"45-day audit score: {d['audit_45_pct']}%" in client.get("/api/preread").json()["text"]
    csv = client.get("/api/scorecards.csv").text
    assert csv.startswith("level,name,pod") and "Department,All claims" in csv
    pods = [s for s in board()["scorecards"] if s["level"] == "Pod"]
    assert sum(p["open_files"] for p in pods) == d["open_files"]


def test_claims_ai_without_a_model_quotes_the_standard_and_refuses_off_topic():
    a = client.post("/api/ask", json={"question": "When must the proof of loss go to the carrier?"}).json()
    assert a["cited"][0]["id"] == "SOP-4" and "30 days" in a["text"]
    assert client.post("/api/ask", json={"question": "Best pizza nearby?"}).json()["cited"] == []


def test_unknown_file_is_404():
    assert client.get("/api/claims/9999").status_code == 404
