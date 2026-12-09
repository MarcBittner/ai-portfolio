from arbgate import engine
from arbgate.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_three_options_is_enough():
    assert "AR-OPT-001:pricing-engine" not in found("holdout")


def test_undecided_stack_needs_no_comparison():
    assert "AR-OPT-001:consent-store" not in found("holdout")


def test_four_workstreams_go_to_change_board():
    assert "Change Board" in found("holdout")["AR-REL-001:dispatch-board"]["blocked"]
    assert found("main")["AR-REL-001:cold-chain-monitoring"]["blocked"] is None


def test_internal_data_needs_no_encryption_rule():
    assert not any(k.startswith("AR-DATA") and k.endswith("pricing-engine") for k in found("holdout"))


def test_holding_a_release_also_clears_the_rollback_finding():
    items = engine.apply_fix(engine.CASES["main"]["items"], "AR-REL-001", "partner-edi-integration")
    assert not any(f["rule"] == "AR-ROLL-001" for f in engine.check(items))


def test_wider_release_ranks_first():
    top = engine.check(engine.CASES["main"]["items"])
    best = max(top, key=lambda f: f["priority"])
    assert best["subject"] == "partner-edi-integration" and best["priority"] == 35
