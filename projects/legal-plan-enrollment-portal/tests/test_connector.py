from connector.app import handle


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
