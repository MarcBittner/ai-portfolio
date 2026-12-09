from payoutgate import engine
from payoutgate.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_freeze_window_starts_at_exactly_ten_thousand():
    assert "freeze window" in found("holdout")["PAY-IDEM-001:payroll-card-load"]["blocked"]
    assert found("holdout")["PAY-IDEM-001:merchant-payout"]["blocked"] is None


def test_failure_rate_thresholds_are_strict():
    assert "PAY-DLQ-001:payroll-card-load" not in found("holdout")  # exactly 1.0
    assert "PAY-DLQ-001:merchant-payout" in found("holdout")  # 1.01
    assert "PAY-RETRY-001:gig-worker-instant-pay" not in found("main")  # exactly 0.5


def test_reconciliation_at_the_target_is_fine():
    assert not any(k.startswith("PAY-RECON") and k.endswith("payroll-card-load") for k in found("holdout"))


def test_higher_volume_ranks_higher():
    assert found("main")["PAY-IDEM-001:push-to-card-payout"]["priority"] == 31
    assert found("main")["PAY-IDEM-001:rtp-benefit-credit"]["priority"] == 30


def test_retry_fix_removes_the_retry_finding():
    items = engine.apply_fix(engine.CASES["main"]["items"], "PAY-RETRY-001", "state-benefit-batch")
    assert not any(f["rule"] == "PAY-RETRY-001" and f["subject"] == "state-benefit-batch" for f in engine.check(items))
