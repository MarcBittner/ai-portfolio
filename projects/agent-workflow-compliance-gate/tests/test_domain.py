from wfgate import engine
from wfgate.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_eval_floor_is_inclusive():
    assert "WF-EVAL-001:fraud-explainer" not in found("main")
    assert "WF-EVAL-001:ledger-sync" in found("holdout")


def test_undeployed_workflow_is_not_an_eval_finding_but_still_leaks_pii():
    h = found("holdout")
    assert "WF-EVAL-001:undeployed-draft" not in h and "WF-PII-001:undeployed-draft" in h


def test_admin_scope_on_money_workflow_is_blocked():
    assert "payments owner" in found("main")["WF-MCP-001:card-limit-agent"]["blocked"]
    assert found("main")["WF-MCP-001:fraud-explainer"]["blocked"] is None


def test_more_pii_fields_rank_higher():
    f = found("main")["WF-PII-001:dispute-triage"]
    assert f["priority"] == 32


def test_taking_workflow_out_of_production_clears_eval_finding():
    items = engine.apply_fix(engine.CASES["main"]["items"], "WF-EVAL-001", "card-limit-agent")
    assert not any(f["rule"] == "WF-EVAL-001" for f in engine.check(items))
