import pytest

from vsar import advisor
from vsar.extract import extract_all


@pytest.fixture(scope="module")
def claims(index):
    return extract_all(index)


def test_cost_rows_follow_the_cited_inputs(claims):
    c = advisor.advise(claims)["cost"]
    render, voice, vision, auth = c["rows"]
    assert c["inputs"]["stories_per_month"] == 800
    assert render["api_per_story"] == 0.6 and render["api_monthly"] == 480
    assert render["custom_monthly"] == round(38000 / 24 + 900, 2) and render["breakeven_stories"] == 4139
    assert voice["api_per_story"] == 0.198 and voice["custom_monthly"] is None
    assert vision["api_per_story"] == 0.36 and vision["breakeven_stories"] == 11065
    assert auth["api_monthly"] == 30
    assert c["api_per_story"] == round(0.6 + 0.198 + 0.36, 3)


def test_volume_above_breakeven_flips_to_build(claims):
    c = advisor.advise(claims, pilots=2, stories=3000)["cost"]
    assert c["rows"][0]["recommendation"] == "build" and c["rows"][1]["recommendation"] == "buy"


def test_vendor_claim_vs_measured_makes_vision_conditional(claims):
    vision = advisor.advise(claims)["cost"]["rows"][2]
    assert vision["recommendation"] == "buy, conditional" and "77.5%" in vision["condition"]


def test_missing_input_is_reported_not_assumed(claims):
    cut = [c for c in claims if c["term"] != "render_price"]
    cut.append({"term": "render_price", "label": "Video render price", "status": "not_found", "value": None})
    render = advisor.advise(cut)["cost"]["rows"][0]
    assert render["recommendation"] == "input missing" and "Video render price" in render["note"]


def test_privacy_screen_flags_the_three_gaps_and_unknowns(claims):
    p = advisor.advise(claims)["privacy"]
    by = {i["key"]: i["status"] for i in p["items"]}
    assert by["consent_method"] == "gap" and by["retention"] == "gap" and by["dpa"] == "gap"
    assert by["isolation"] == "pass"
    assert by["school_official"] == by["biometric_notice"] == by["deletion_process"] == "unknown"
    assert p["applies_coppa"] and "Not legal advice" in p["label"]


def test_verifiable_consent_passes(claims):
    patched = [{**c, "value": "a signed form returned by the parent"} if c["term"] == "consent_method" else c for c in claims]
    by = {i["key"]: i["status"] for i in advisor.advise(patched)["privacy"]["items"]}
    assert by["consent_method"] == "pass"


def test_agency_score_uses_last_readable_price_and_flags_it(claims):
    a = advisor.advise(claims)["agency"]
    price = next(i for i in a["items"] if i["key"] == "agency_price")
    assert price["earned"] == 0 and "$34,000 over" in price["why"] and "illegible" in price["why"]
    assert (a["score"], a["of"], a["verdict"]) == (18, 100, "do not sign as written")
    assert any("Definition of Done" in x for x in a["asks"])


def test_reviewer_correction_changes_the_score(claims):
    fixed = [{**c, "status": "corrected", "value": "$175,000"} if c["term"] == "agency_price" else c for c in claims]
    price = next(i for i in advisor.advise(fixed)["agency"]["items"] if i["key"] == "agency_price")
    assert price["earned"] == 15


def test_network_shortfall_is_computed(claims):
    n = advisor.advise(claims)["network"]
    assert n["status"] == "gap" and n["need_mbps"] == 72 and "short by 22" in n["why"]
    assert n["remote_update"].startswith("not described")


def test_findings_are_ordered_high_first(claims):
    sev = [f["severity"] for f in advisor.advise(claims)["findings"]]
    assert sev == sorted(sev, key={"high": 0, "med": 1, "info": 2}.get) and sev[0] == "high"
