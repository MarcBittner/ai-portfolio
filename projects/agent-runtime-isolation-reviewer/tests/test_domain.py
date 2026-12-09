from runtimegate import engine
from runtimegate.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_microvm_move_blocked_only_when_it_breaks_the_cold_start_target():
    assert "would break the 250 ms" in found("main")["RT-ISO-001:agents-sandbox"]["blocked"]
    assert found("main")["RT-ISO-001:internal-tools"]["blocked"] is None
    assert found("holdout")["RT-ISO-001:edge-trial"]["blocked"] is None  # 100 + 150 is exactly the target


def test_cold_start_at_target_is_fine_and_one_over_is_not():
    assert "RT-COLD-001:edge-pop" not in found("main")
    assert "RT-COLD-001:eu-burst" in found("holdout")


def test_twenty_layers_is_allowed():
    assert "RT-BLD-001:edge-pop" not in found("main")
    assert "RT-BLD-001:batch-builders" in found("holdout")


def test_trusted_pool_with_open_egress_is_not_flagged():
    assert "RT-NET-001:build-workers" not in found("main")


def test_isolation_fix_adds_the_start_penalty():
    items = engine.apply_fix(engine.CASES["holdout"]["items"], "RT-ISO-001", "edge-trial")
    p = next(x for x in items if x["name"] == "edge-trial")
    assert p["isolation"] == "firecracker" and p["cold_start_ms"] == 250
