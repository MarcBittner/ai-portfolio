import copy

import pytest
from django.test import Client

from claimsdesk import api
from claimsdesk.data import FEED_BATCH
from claimsdesk.workflow import Desk


@pytest.fixture()
def client(monkeypatch):
    desk = Desk(pace=0.0, start_worker=False)
    monkeypatch.setattr(api, "DESK", desk)
    return Client(), desk


def test_health_and_claims(client):
    web, _desk = client
    assert web.get("/health").status_code == 200
    response = web.get("/api/claims")
    assert response.status_code == 200
    body = response.json()
    assert len(body["claims"]) == 6
    assert body["claims"][0]["id"] == "CLM-2041"
    assert "action_label" in body["claims"][0]


def test_claim_detail_masks_note_and_404s_unknown(client):
    web, _desk = client
    response = web.get("/api/claims/CLM-2041")
    assert response.status_code == 200
    detail = response.json()
    assert "555-0187" not in detail["note_redacted"]
    assert "[PHONE]" in detail["note_redacted"]
    assert detail["risk"]["band"] == "high"
    assert web.get("/api/claims/NOPE").status_code == 404


def test_read_note_rules_mode(client):
    web, _desk = client
    response = web.post("/api/claims/CLM-2041/read-note", {"mode": "rules"}, content_type="application/json")
    assert response.status_code == 200
    body = response.json()
    assert body["mode_used"] == "rules"
    assert body["accepted"]
    assert web.post("/api/claims/CLM-2041/read-note", {"mode": "magic"}, content_type="application/json").status_code == 400
    assert web.post("/api/claims/NOPE/read-note", {"mode": "rules"}, content_type="application/json").status_code == 404


def test_integration_returns_202_then_200_for_same_key(client):
    web, desk = client
    first = web.post("/api/integrations/claim-feed", {"idempotency_key": "key-1"}, content_type="application/json")
    assert first.status_code == 202
    job_id = first.json()["job_id"]
    assert first.json()["created"] is True
    second = web.post("/api/integrations/claim-feed", {"idempotency_key": "key-1"}, content_type="application/json")
    assert second.status_code == 200
    assert second.json()["job_id"] == job_id
    assert second.json()["created"] is False
    desk.process_job(job_id)
    job = web.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "completed"
    assert len(job["items"]) == 3
    assert len(job["dead_letters"]) == 1
    assert web.get("/api/jobs").json()["jobs"][0]["id"] == job_id
    assert web.get("/api/jobs/nope").status_code == 404


def test_decision_and_queue_endpoints(client):
    web, _desk = client
    bad = web.post("/api/claims/CLM-2041/decision", {"decision": "maybe", "action": "routine"}, content_type="application/json")
    assert bad.status_code == 400
    ok = web.post("/api/claims/CLM-2041/decision", {"decision": "confirm", "action": "nurse_call_24h", "reviewer": "dana"}, content_type="application/json")
    assert ok.status_code == 200
    queue = web.get("/api/intervention-queue").json()["queue"]
    row = [r for r in queue if r["claim_id"] == "CLM-2041"][0]
    assert row["decision"] == "confirm"
    audit = web.get("/api/audit").json()
    assert audit["verified"] is True
    assert any(e["kind"] == "claim.decision" for e in audit["entries"])


def test_eval_endpoint_passes(client):
    web, _desk = client
    response = web.post("/api/eval", content_type="application/json")
    assert response.status_code == 200
    body = response.json()
    assert body["failed"] == 0
    assert body["passed"] >= 6


def test_workflow_route_rejects_unknown_claim_keeps_valid(client):
    _web, desk = client
    batch = copy.deepcopy(FEED_BATCH)
    job, _ = desk.submit_feed("k", batch)
    desk.process_job(job["id"])
    detail = desk.get_job(job["id"])
    assert {i["claim_id"] for i in detail["items"]} == {"CLM-2061", "CLM-2062", "CLM-2063"}
