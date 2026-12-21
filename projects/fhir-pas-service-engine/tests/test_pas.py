from pas_engine.pas import (
    PAS_CLAIM_PROFILE,
    X12_278_CROSSWALK,
    build_pas_bundle,
    npi_valid,
    parse_claim_response,
    request_errors,
    sample_request,
    sample_response,
    validate_pas_bundle,
)


def test_npi_check_digit():
    assert npi_valid("1234567893")
    assert not npi_valid("1234567890")
    assert not npi_valid("12345")
    assert not npi_valid("3234567893")


def test_valid_request_has_no_errors():
    assert request_errors(sample_request("approve")["request"]) == []


def test_invalid_request_reports_every_field_problem():
    codes = {e["code"] for e in request_errors(sample_request("invalid")["request"])}
    assert {"MISSING_MEMBER_ID", "INVALID_NPI", "INVALID_QUANTITY", "MISSING_DIAGNOSIS",
            "MISSING_CLINICAL_NOTE"} <= codes


def test_build_and_validate_pas_bundle():
    req = sample_request("approve")["request"]
    bundle = build_pas_bundle(req)
    assert bundle["resourceType"] == "Bundle" and bundle["type"] == "collection"
    claim = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Claim")
    assert claim["use"] == "preauthorization"
    assert claim["meta"]["profile"] == [PAS_CLAIM_PROFILE]
    assert len(bundle["entry"]) == 6
    checks = validate_pas_bundle(bundle)
    assert all(c["pass"] for c in checks)
    assert len(checks) == 14


def test_validation_catches_a_broken_claim():
    bundle = build_pas_bundle(sample_request("approve")["request"])
    claim = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Claim")
    claim["use"] = "claim"
    claim["meta"]["profile"] = []
    claim["item"][0]["quantity"]["value"] = 0
    failed = {c["name"] for c in validate_pas_bundle(bundle) if not c["pass"]}
    assert "Claim.use is preauthorization" in failed
    assert "Claim carries the PAS profile URL" in failed
    assert "Claim.item has a coded service, positive quantity and service date" in failed


def test_validation_catches_unresolved_reference():
    bundle = build_pas_bundle(sample_request("approve")["request"])
    claim = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Claim")
    claim["patient"]["reference"] = "urn:uuid:missing"
    failed = {c["name"] for c in validate_pas_bundle(bundle) if not c["pass"]}
    assert "Claim.patient resolves to a Patient in the bundle" in failed


def test_parse_all_response_classes():
    expected = {
        "approved": ("approved", "A1", "AUTH-NW-77412", 1),
        "partial": ("partial", "A2", "AUTH-NW-77413", 1),
        "denied": ("denied", "A3", None, 0),
        "pended": ("pended", "A4", None, 0),
    }
    for scenario, (status, action, auth, qty) in expected.items():
        parsed = parse_claim_response(sample_response(scenario))
        assert parsed["ok"] and parsed["decision"], scenario
        d = parsed["decision"]
        assert d["status"] == status
        assert d["action_code"] == action
        assert d["auth_reference"] == auth
        assert d["approved_quantity"] == qty
        assert d["patient"]["member_id"] == "NW-88213-04"
        assert d["service"]["code"] == "29881"


def test_parse_denied_reason_is_carried():
    d = parse_claim_response(sample_response("denied"))["decision"]
    assert d["reason_code"] == "NOT_MEDICALLY_NECESSARY"
    assert "conservative therapy" in d["reason"]


def test_parse_missing_claimresponse_is_rejected():
    parsed = parse_claim_response({"resourceType": "Bundle", "type": "collection", "entry": []})
    assert not parsed["ok"]
    assert parsed["errors"][0]["code"] == "MISSING_CLAIM_RESPONSE"


def test_crosswalk_covers_request_and_response_elements():
    x12 = " ".join(row["x12"] for row in X12_278_CROSSWALK)
    pas = " ".join(row["pas"] for row in X12_278_CROSSWALK)
    for token in ("BHT03", "UM02", "NM1*IL", "NM1*PR", "HCR01", "HCR02"):
        assert token in x12
    for token in ("Claim.use", "Patient", "ClaimResponse.preAuthRef"):
        assert token in pas
