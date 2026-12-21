from freightgate import model
from freightgate.adjustments import BY_ID
from freightgate.experiment import arm
from freightgate.guardrails import check
from freightgate.pipeline import base_sample


def test_model_recovers_cost_coefficients():
    m = model.fit()
    assert m.mape < 0.05
    assert abs(m.coef[1] - model.TRUE_COEF[1]) < 0.15


def test_guardrails_block_oversized_and_thin_margin_changes():
    sample = base_sample(model.fit())
    failed = {a: [c["rule"] for c in check(BY_ID[a], sample) if not c["ok"]]
              for a in ("ai-lift-all", "ai-peak-cut", "human-cut-all")}
    assert failed["ai-lift-all"] == ["bounded move"]
    assert "peak protection" in failed["ai-peak-cut"]
    assert "margin floor" in failed["human-cut-all"]


def test_arm_assignment_is_stable_and_balanced():
    assert arm("x", 5) == arm("x", 5)
    share = sum(arm("x", i) == "treatment" for i in range(2000)) / 2000
    assert 0.45 < share < 0.55
