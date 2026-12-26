from datetime import date

from denialplanner import fixes, scrub

TODAY = date(2026, 5, 11)

CPT_RULES = {
    "99215": {"allowed_modifiers": ["25", "95"], "allowed_pos": ["11", "02", "10"], "mue_limit": 1,
              "auth_required": False},
    "73721": {"allowed_modifiers": ["RT", "LT", "26", "TC"], "allowed_pos": ["11", "22"], "mue_limit": 1,
              "auth_required": True},
    "97110": {"allowed_modifiers": ["GP", "59"], "allowed_pos": ["11", "12"], "mue_limit": 4,
              "auth_required": False},
}


def good_claim(**over):
    claim = {
        "payer_id": 1,
        "dos": date(2026, 4, 2),
        "rendering_npi": "1234567893",
        "prior_auth": "",
        "patient": {"name": "Dana Whitfield", "dob": date(1979, 3, 14)},
        "coverage": {"member_id": "NS44102881", "subscriber_name": "Dana Whitfield",
                     "subscriber_dob": date(1979, 3, 14), "relationship": "self", "payer_id": 1,
                     "active_from": date(2026, 1, 1), "active_to": None,
                     "verified_on": date(2026, 3, 30)},
        "diagnoses": [{"position": 1, "code": "M25.511"}],
        "lines": [{"position": 1, "cpt": "99215", "modifiers": ["25"], "units": 1, "pos": "11",
                   "dx_pointers": [1], "charge_cents": 24500}],
        "cpt_rules": CPT_RULES,
    }
    claim.update(over)
    return claim


def codes(claim):
    return [f["code"] for f in scrub.scrub(claim, TODAY)]


def test_the_npi_check_digit_is_the_real_one():
    assert scrub.npi_check_digit("123456789") == 3
    assert scrub.npi_valid("1234567893")
    assert not scrub.npi_valid("1234567890")
    assert not scrub.npi_valid("123456789")
    assert not scrub.npi_valid("9234567893")
    assert not scrub.npi_valid("")
    assert not scrub.npi_valid(None)


def test_a_clean_claim_has_no_edit():
    assert codes(good_claim()) == []


def test_coverage_held_by_another_person_is_an_error_a_person_must_settle():
    claim = good_claim()
    claim["coverage"] = dict(claim["coverage"], subscriber_name="Dana Whitfield",
                             subscriber_dob=date(1964, 8, 2), member_id="NS44102882")
    found = scrub.scrub(claim, TODAY)
    identity = next(f for f in found if f["code"] == "COVERAGE_IDENTITY")
    assert identity["severity"] == "error" and identity["fix_class"] == "coverage"
    assert "born 1964-08-02" in identity["message"] and "Dana Whitfield born 1979-03-14" in identity["message"]
    assert identity["fix_class"] in fixes.NEVER_BULK


def test_coverage_that_ended_before_the_date_of_service():
    claim = good_claim()
    claim["coverage"] = dict(claim["coverage"], active_to=date(2026, 2, 28))
    assert "COVERAGE_TERMINATED" in codes(claim)


def test_unverified_and_stale_coverage_are_warnings_not_errors():
    claim = good_claim()
    claim["coverage"] = dict(claim["coverage"], verified_on=None)
    assert [f["severity"] for f in scrub.scrub(claim, TODAY) if f["code"] == "COVERAGE_UNVERIFIED"] == ["warning"]
    claim["coverage"] = dict(claim["coverage"], verified_on=date(2025, 9, 1))
    assert "COVERAGE_STALE" in codes(claim)
    assert scrub.blocking(scrub.scrub(claim, TODAY)) == []


def test_line_level_edits():
    bad_modifier = good_claim()
    bad_modifier["lines"][0]["modifiers"] = ["59"]
    assert "MODIFIER_INVALID" in codes(bad_modifier)

    bad_pos = good_claim()
    bad_pos["lines"][0]["pos"] = "21"
    assert "POS_INVALID" in codes(bad_pos)

    too_many = good_claim()
    too_many["lines"] = [{"position": 1, "cpt": "97110", "modifiers": ["GP"], "units": 6, "pos": "11",
                          "dx_pointers": [1], "charge_cents": 18000}]
    message = next(f["message"] for f in scrub.scrub(too_many, TODAY) if f["code"] == "UNITS_EXCEED")
    assert "6 units against a limit of 4" in message

    bad_pointer = good_claim()
    bad_pointer["lines"][0]["dx_pointers"] = [3]
    assert "DX_POINTER_INVALID" in codes(bad_pointer)


def test_a_code_that_needs_prior_authorisation_without_one():
    claim = good_claim()
    claim["lines"] = [{"position": 1, "cpt": "73721", "modifiers": ["RT"], "units": 1, "pos": "22",
                       "dx_pointers": [1], "charge_cents": 98000}]
    assert "AUTH_MISSING" in codes(claim)
    claim["prior_auth"] = "AUTH-70214"
    assert codes(claim) == []


def test_errors_come_before_warnings():
    claim = good_claim(rendering_npi="1234567890")
    claim["coverage"] = dict(claim["coverage"], verified_on=None)
    severities = [f["severity"] for f in scrub.scrub(claim, TODAY)]
    assert severities == sorted(severities, key=lambda s: 0 if s == "error" else 1)
    assert len(scrub.blocking(scrub.scrub(claim, TODAY))) == 1
