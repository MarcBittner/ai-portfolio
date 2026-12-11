from vaarb import engine
from vaarb.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_three_catalog_alternatives_is_enough():
    assert "ARB-CAT-001:contract-ai-reviewer" not in found("holdout")


def test_undecided_purchase_needs_no_catalog_check():
    assert "ARB-CAT-001:customer-survey-tool" not in found("holdout")


def test_four_integrations_go_to_full_board():
    assert "full board" in found("holdout")["ARB-GO-001:data-warehouse-connector"]["blocked"]
    assert found("main")["ARB-GO-001:support-chat-llm"]["blocked"] is None


def test_internal_data_needs_no_dpa():
    assert not any(k.startswith("ARB-DATA") and k.endswith("contract-ai-reviewer") for k in found("holdout"))


def test_holding_go_live_also_clears_the_owner_finding():
    items = engine.apply_fix(engine.CASES["main"]["items"], "ARB-GO-001", "acquired-crm-integration")
    assert not any(f["rule"] == "ARB-OWN-001" for f in engine.check(items))


def test_widest_request_ranks_first():
    top = engine.check(engine.CASES["main"]["items"])
    best = max(top, key=lambda f: f["priority"])
    assert best["subject"] == "acquired-crm-integration" and best["priority"] == 35
