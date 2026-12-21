from tpreview import engine
from tpreview.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_three_options_is_enough():
    assert not any(k.startswith("TP-OPT") for k in found("holdout"))


def test_undecided_stack_needs_no_comparison():
    assert "TP-OPT-001:usage-forecast" not in found("holdout")


def test_four_orgs_go_to_the_committee():
    assert "Technical Leadership Committee" in found("holdout")["TP-REL-001:sampling-controller"]["blocked"]
    assert found("main")["TP-REL-001:alert-routing-k8s-rollout"]["blocked"] is None


def test_unreleased_design_needs_no_gitops_or_rollback():
    assert not any(k.startswith(("TP-GIT", "TP-ROLL")) and k.endswith("billing-meter-export") for k in found("clean"))


def test_holding_a_release_also_clears_gitops_and_rollback():
    items = engine.apply_fix(engine.CASES["main"]["items"], "TP-REL-001", "kafka-topic-per-tenant-migration")
    assert not any(f["rule"] in {"TP-GIT-001", "TP-ROLL-001"} and f["subject"].startswith("kafka") for f in engine.check(items))


def test_wider_release_ranks_first():
    top = engine.check(engine.CASES["main"]["items"])
    best = max(top, key=lambda f: f["priority"])
    assert best["subject"] == "kafka-topic-per-tenant-migration" and best["priority"] == 35
