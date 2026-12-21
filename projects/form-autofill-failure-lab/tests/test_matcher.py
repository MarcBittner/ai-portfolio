import pytest
from fastapi.testclient import TestClient

from autofill.api import app
from autofill.forms import EXPECTED, SYNONYMS
from autofill.matcher import match_v1, match_v2

client = TestClient(app)


def field(**kw):
    base = {"id": "x", "label": "", "name": "", "placeholder": "", "aria": "", "autocomplete": "",
            "type": "text", "options": []}
    return {**base, **kw}


def test_v1_misses_synonym_label_that_v2_fills():
    f = field(label="Mobile number", name="m")
    assert match_v1(f)["status"] == "failed"
    assert match_v2(f)["key"] == "phone"


def test_select_option_is_mapped_through_country_alias():
    r = match_v2(field(label="Country of residence", type="select", options=["USA", "Canada"]))
    assert (r["key"], r["value"]) == ("country", "USA")


def test_select_without_matching_option_reports_the_option_gap():
    r = match_v2(field(label="Country", type="select", options=["Canada"]))
    assert r["status"] == "failed" and "no option" in r["why"]


def test_autocomplete_hint_beats_confirm_blocker():
    assert match_v2(field(name="email_confirm", autocomplete="email"))["key"] == "email"


@pytest.mark.parametrize("label", ["Company name", "Referrer name", "Pronouns"])
def test_non_profile_fields_are_skipped_not_filled(label):
    assert match_v2(field(label=label))["status"] == "skipped"


def test_field_without_any_signal_says_so():
    assert "no label" in match_v2(field())["why"]


def test_current_city_fails_until_rule_added_then_regression_passes():
    assert client.get("/api/regression").json()["all_v2_pass"] is False
    client.post("/api/rules", json={"key": "city", "phrase": "Current city"})
    try:
        assert client.get("/api/regression").json()["all_v2_pass"] is True
    finally:
        SYNONYMS["city"].remove("current city")


def test_v2_never_fills_a_field_wrongly_on_any_form():
    for fid in EXPECTED:
        assert client.post("/api/fill", json={"form_id": fid, "matcher": "v2"}).json()["wrong"] == []


def test_pipeline_dedupes_across_sources_and_reports_stage_times():
    r = client.post("/api/pipeline").json()
    assert r["out"] == 4 and set(r["stage_ms"]) == {"fetch", "normalise", "dedupe"}


def test_feedback_is_counted():
    n = client.post("/api/feedback", json={"form_id": "plain", "field_id": "a1"}).json()["count"]
    assert n >= 1 and client.get("/api/metrics").json()["feedback_count"] == n


def test_health():
    assert client.get("/health").status_code == 200
