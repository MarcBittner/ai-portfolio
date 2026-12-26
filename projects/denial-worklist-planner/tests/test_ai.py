import pytest

from denialplanner import ai

CLAIM = {"carc": "CO-16", "rarc": "",
         "remark": "CLAIM/SERVICE LACKS INFORMATION. RENDERING PROVIDER IDENTIFIER MISSING."}
CODE = {"key": "CO-16", "fix_class": "coverage", "minutes": 9,
        "appeals_worked": 212, "appeals_overturned": 141}

NPI_EDIT = {"code": "NPI_INVALID", "severity": "error", "field": "rendering_npi",
            "message": "fails the check digit", "fix_class": "npi"}
COVERAGE_EDIT = {"code": "COVERAGE_IDENTITY", "severity": "error", "field": "coverage_id",
                 "message": "held by another person", "fix_class": "coverage"}
WARNING_ONLY = {"code": "COVERAGE_STALE", "severity": "warning", "field": "coverage_id",
                "message": "old", "fix_class": "coverage"}


def says(payload, label="test model"):
    return lambda *args: (payload, label)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_the_model_beats_the_code_table_when_the_remark_names_the_real_field():
    out = ai.triage(CLAIM, CODE, [NPI_EDIT],
                    chat=says({"fix_class": "npi", "field": "rendering_npi",
                               "why": "the remark names the rendering provider identifier"}))
    assert out["accepted"] and out["source"] == "test model"
    assert out["fix_class"] == "npi" and out["field"] == "rendering_npi"


def test_a_fix_the_claim_has_no_edit_for_is_thrown_away():
    out = ai.triage(CLAIM, CODE, [COVERAGE_EDIT],
                    chat=says({"fix_class": "npi", "field": "rendering_npi", "why": "guess"}))
    assert not out["accepted"] and out["source"] == "Reason code table (no model)"
    assert "no open edit of that kind" in out["checked"] and "coverage" in out["checked"]
    assert out["fix_class"] == "coverage"


def test_an_invented_fix_class_or_field_is_thrown_away():
    made_up = ai.triage(CLAIM, CODE, [NPI_EDIT],
                        chat=says({"fix_class": "call_the_payer", "field": "rendering_npi"}))
    assert "not a fix this tool can make" in made_up["checked"]
    wrong_field = ai.triage(CLAIM, CODE, [NPI_EDIT],
                            chat=says({"fix_class": "npi", "field": "patient_name"}))
    assert "not a field on a claim" in wrong_field["checked"]
    other_field = ai.triage(CLAIM, CODE, [NPI_EDIT, COVERAGE_EDIT],
                            chat=says({"fix_class": "npi", "field": "prior_auth"}))
    assert "the open edits are on" in other_field["checked"]


def test_a_clean_claim_takes_no_suggestion_at_all():
    out = ai.triage(CLAIM, CODE, [WARNING_ONLY],
                    chat=says({"fix_class": "coverage", "field": "coverage_id"}))
    assert "passes every edit" in out["checked"] and out["fix_class"] == "appeal"


def test_a_dead_gateway_falls_back_to_the_code_table():
    def dead(*args):
        raise OSError("connection refused")

    out = ai.triage(CLAIM, CODE, [COVERAGE_EDIT], chat=dead)
    assert out["source"] == "Reason code table (no model)"
    assert out["checked"] == "The model gateway did not answer (OSError)."
    assert out["fix_class"] == "coverage" and 'The table files CO-16 under' in out["why"]


def test_rubbish_from_the_gateway_falls_back_too():
    for payload in ("not json", 42, None, {"why": "no fix class"}):
        out = ai.triage(CLAIM, CODE, [COVERAGE_EDIT], chat=says(payload))
        assert not out["accepted"] and out["fix_class"] == "coverage"


def test_with_no_gateway_the_code_table_answers_and_says_so():
    out = ai.triage(CLAIM, CODE, [NPI_EDIT])
    assert out["source"] == "Reason code table (no model)"
    assert out["checked"] == "No model gateway is configured."
    assert out["fix_class"] == "npi"
    assert "no open edit on this claim supports" in out["why"]
