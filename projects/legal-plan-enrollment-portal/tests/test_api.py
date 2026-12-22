from datetime import date, timedelta

import pytest

pytestmark = pytest.mark.django_db


def test_health_reports_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] in ("sqlite", "postgresql")


def test_meta_lists_members_matter_types_and_external_systems(client, seeded):
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert len(body["members"]) == 5
    assert {m["employee_id"] for m in body["members"]} == {"M-1001", "M-1002", "M-1003", "M-1004", "M-1005"}
    assert len(body["matter_types"]) == 4
    assert body["connector_ok"] is True
    assert {s["system"] for s in body["systems"]} >= {"employer-hr-feed", "provider-network", "billing-ledger"}
    dana = next(m for m in body["members"] if m["employee_id"] == "M-1001")
    assert dana["plan_code"] == "GOLD"
    assert any(row["matter_type"] == "will_estate" and row["coverage_percent"] == 100 for row in dana["coverages"])


def test_eligibility_eligible_member(client, seeded):
    response = client.post("/api/v1/members/M-1001/eligibility", {"matter_type": "will_estate"}, format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    assert body["coverage_percent"] == 100
    assert body["feed"]["plan_code"] == "GOLD"
    assert body["request_id"].startswith("req-")


def test_eligibility_refuses_waiting_period(client, seeded):
    response = client.post("/api/v1/members/M-1003/eligibility", {"matter_type": "will_estate"}, format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["days_enrolled"] == 15
    assert any("Waiting period is 30 days" in reason for reason in body["reasons"])


def test_eligibility_rejects_unknown_matter_type(client, seeded):
    response = client.post("/api/v1/members/M-1001/eligibility", {"matter_type": "spaceship"}, format="json")
    assert response.status_code == 400


def test_matter_submission_recovers_from_transient_provider_failure(client, seeded):
    payload = {
        "member_id": "M-1001",
        "matter_type": "will_estate",
        "description": "Draft will after a move",
        "provider_fault": "transient",
    }
    response = client.post("/api/v1/matters", payload, format="json")
    assert response.status_code == 201
    matter = response.json()["matter"]
    assert matter["status"] == "scheduled"
    assert matter["coverage_percent"] == 100
    assert matter["attorney"]
    assert matter["booking_ref"].startswith("BK-")
    assert matter["packet_id"].startswith("PK-")
    assert matter["documents"]
    assert matter["gross_fee"] == "450.00"
    assert matter["plan_pays"] == "450.00"
    assert matter["member_due"] == "0.00"
    trace = matter["trace"]
    provider = [row for row in trace if row["service"] == "provider-network"]
    assert [row["attempt"] for row in provider] == [1, 2]
    assert provider[0]["status_code"] == 503
    assert provider[0]["outcome"] == "retry"
    assert provider[1]["status_code"] == 200
    assert provider[1]["outcome"] == "ok"
    services = [row["service"] for row in trace]
    for name in ("employer-hr-feed", "provider-network", "document-vault", "billing-ledger", "notification-gateway"):
        assert name in services


def test_matter_submission_for_uncovered_matter_type_stops_at_rules(client, seeded):
    response = client.post(
        "/api/v1/matters",
        {"member_id": "M-1004", "matter_type": "contract_review", "description": "Review a lease"},
        format="json",
    )
    assert response.status_code == 201
    matter = response.json()["matter"]
    assert matter["status"] == "not_eligible"
    assert matter["reasons"]
    assert matter["booking_ref"] == ""
    assert matter["billing_entry_id"] == ""
    assert not any(row["service"] == "billing-ledger" for row in matter["trace"])


def test_matter_outage_fails_then_retry_succeeds_without_duplicate_steps(client, seeded):
    response = client.post(
        "/api/v1/matters",
        {"member_id": "M-1002", "matter_type": "identity_theft", "description": "Identity theft defense", "provider_fault": "outage"},
        format="json",
    )
    assert response.status_code == 201
    failed = response.json()["matter"]
    assert failed["status"] == "integration_failed"
    assert failed["failed_step"] == "provider_hold"
    assert failed["error_detail"]
    provider_attempts = [row for row in failed["trace"] if row["service"] == "provider-network"]
    assert len(provider_attempts) == 3
    assert all(row["status_code"] == 503 for row in provider_attempts)
    first_request_id = failed["request_id"]

    retry = client.post(f"/api/v1/matters/{failed['code']}/retry", {"provider_fault": "none"}, format="json")
    assert retry.status_code == 200
    fixed = retry.json()["matter"]
    assert fixed["status"] == "scheduled"
    assert fixed["failed_step"] == ""
    assert fixed["request_id"] != first_request_id
    assert fixed["attorney"]
    assert fixed["packet_id"].startswith("PK-")
    assert fixed["member_due"] == "0.00"
    billing_rows = [row for row in fixed["trace"] if row["service"] == "billing-ledger"]
    assert len(billing_rows) == 1
    assert billing_rows[0]["outcome"] == "ok"


def test_matter_list_and_detail(client, seeded):
    listing = client.get("/api/v1/matters")
    assert listing.status_code == 200
    codes = [m["code"] for m in listing.json()["matters"]]
    assert "MT-SAMPLE-01" in codes
    detail = client.get("/api/v1/matters/MT-SAMPLE-01")
    assert detail.status_code == 200
    assert detail.json()["matter"]["attorney"] == "Ruth Calloway"
    today = date.today()
    later = {f"{d:%a} {d.day} {d:%b}" for d in (today + timedelta(days=n) for n in range(1, 8))}
    assert detail.json()["matter"]["slot"].split(",")[0] in later
    assert client.get("/api/v1/matters/NOPE").status_code == 404
