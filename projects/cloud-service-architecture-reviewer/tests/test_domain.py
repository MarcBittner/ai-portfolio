from csar import engine
from csar.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_cost_limit_is_strictly_greater():
    f = found("holdout")
    assert "CS-COST-001:feeds" in f  # 1401 > 1400
    assert "CS-COST-001:pricing" not in f  # exactly +40 percent is allowed


def test_big_budget_step_is_blocked_with_reason():
    f = found("holdout")["CS-HA-001:ledger"]
    assert f["blocked"] and "11000" in f["blocked"]


def test_shared_datastore_with_three_readers_needs_migration_plan():
    assert "migration plan" in found("holdout")["CS-BND-001:catalog"]["blocked"]
    assert found("holdout")["CS-BND-001:search"]["blocked"] is None


def test_stateless_service_in_one_zone_is_fine():
    assert not any(k.endswith(":notifier") for k in found("main"))


def test_ha_fix_scales_baseline_so_cost_rule_stays_quiet():
    items = engine.apply_fix(engine.CASES["main"]["items"], "CS-HA-001", "doc-store")
    assert not any(f["subject"] == "doc-store" for f in engine.check(items))


def test_priority_prefers_wider_blast_radius():
    f = found("main")
    assert f["CS-BND-001:renewals-engine"]["priority"] == 22
