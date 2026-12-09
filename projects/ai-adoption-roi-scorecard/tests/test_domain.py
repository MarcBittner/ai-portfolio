from roiscore import engine
from roiscore.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_exactly_25_percent_worse_is_allowed_but_more_is_not():
    h = found("holdout")
    assert "AI-QUAL-001:booking-flow" not in h and "AI-QUAL-001:referrals" in h


def test_cost_equal_to_value_is_fine():
    assert "AI-ROI-001:booking-flow" not in found("holdout")


def test_no_agents_means_no_adoption_findings():
    assert not any(k.endswith(":fare-alerts") and not k.startswith("AI-FRESH") for k in found("holdout"))


def test_very_stale_pipeline_needs_incident_review():
    assert "incident review" in found("main")["AI-FRESH-001:pricing-data"]["blocked"]
    assert found("main")["AI-FRESH-001:deal-ingest"]["blocked"] is None
    assert "incident review" in found("holdout")["AI-FRESH-001:fare-alerts"]["blocked"]


def test_roi_fix_caps_spend_at_half_the_value():
    items = engine.apply_fix(engine.CASES["main"]["items"], "AI-ROI-001", "member-app-ios")
    assert next(t for t in items if t["name"] == "member-app-ios")["agent_cost_usd"] == 400
