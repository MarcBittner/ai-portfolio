from datetime import date, timedelta

from connector.app import ATTORNEYS, handle


def test_billing_splits_gross_by_coverage_percent():
    code, body = handle("POST", "/v1/billing/ledger", {}, {"matter_id": "MT-1", "matter_type": "will_estate", "coverage_percent": 80}, {})
    assert code == 200
    assert body["gross"] == "450.00"
    assert body["plan_pays"] == "360.00"
    assert body["member_due"] == "90.00"
    assert body["entry_id"].startswith("BL-")


def test_provider_hold_transient_failure_clears_on_retry():
    payload = {"matter_id": "MT-2", "matter_type": "will_estate", "state": "IL", "simulate_fault": "transient"}
    code, body = handle("POST", "/v1/providers/hold", {}, payload, {"x-retry-attempt": "0"})
    assert code == 503
    assert body["retryable"] is True
    code, body = handle("POST", "/v1/providers/hold", {}, payload, {"x-retry-attempt": "1"})
    assert code == 200
    assert body["booking_ref"].startswith("BK-")
    assert body["slot"]


def test_provider_hold_outage_keeps_failing():
    payload = {"matter_id": "MT-3", "matter_type": "will_estate", "state": "IL", "simulate_fault": "outage"}
    for attempt in ("0", "1", "2"):
        code, body = handle("POST", "/v1/providers/hold", {}, payload, {"x-retry-attempt": attempt})
        assert code == 503
        assert body["retryable"] is False


def test_eligibility_verify_returns_employer_feed_record():
    code, body = handle("POST", "/v1/eligibility/verify", {}, {"employee_id": "M-1003"}, {})
    assert code == 200
    assert body["status"] == "active"
    assert body["plan_code"] == "SILVER"
    assert body["source_system"] == "employer-hr-feed"
    code, _ = handle("POST", "/v1/eligibility/verify", {}, {"employee_id": "NOPE"}, {})
    assert code == 404


def test_document_packet_lists_documents_for_matter_type():
    code, body = handle("POST", "/v1/documents/packet", {}, {"matter_id": "MT-4", "matter_type": "will_estate"}, {})
    assert code == 200
    assert body["packet_id"].startswith("PK-")
    assert "Draft will" in body["documents"]


def test_slots_filter_by_state():
    code, body = handle("GET", "/v1/providers/slots", {"matter_type": "contract_review", "state": "NY"}, {}, {})
    assert code == 200
    assert [row["state"] for row in body["slots"]] == ["NY"]


def _upcoming(slot: str) -> bool:
    today = date.today()
    later = {f"{d:%a} {d.day} {d:%b}" for d in (today + timedelta(days=n) for n in range(1, 8))}
    return slot.split(",")[0] in later


def test_every_slot_is_after_today():
    for matter_type in ATTORNEYS:
        _, body = handle("GET", "/v1/providers/slots", {"matter_type": matter_type}, {}, {})
        assert all(_upcoming(row["slot"]) for row in body["slots"]), body["slots"]
        _, held = handle("POST", "/v1/providers/hold", {}, {"matter_id": "MT-9", "matter_type": matter_type}, {})
        assert _upcoming(held["slot"]), held["slot"]
