import pytest

from trace_eval.agents import run_agent
from trace_eval.data import build_pool, golden
from trace_eval.evaluate import evaluate, gate, run_with_gate
from trace_eval.judges import JudgeNotCalibrated, calibrate, require_calibrated
from trace_eval.patterns import mine
from trace_eval.scorers import score

POOL = build_pool()


def _case(slice_: str, trait: str) -> dict:
    return next(c for c in POOL if c["slice"] == slice_ and trait in c["traits"])


def test_pool_shape():
    assert len(POOL) == 72 and len({c["id"] for c in POOL}) == 72
    assert len(golden(POOL)) == 32
    assert all(not set(c["traits"]) - {"angry"} for c in golden(POOL))


def test_agents_deterministic():
    c = POOL[0]
    assert run_agent("v1-prod", c) == run_agent("v1-prod", c)


def test_terse_refund_breaks_policy_in_v1_only():
    c = _case("refund", "terse")
    assert score(run_agent("v1-prod", c), c)["failed"] == ["policy"]
    assert score(run_agent("v2-fixed", c), c)["passed"]


def test_zero_id_is_mangled_then_invented():
    c = _case("order_status", "zero_id")
    t = run_agent("v1-prod", c)
    assert t["spans"][1]["error"] == "not_found"
    assert score(t, c)["failed"] == ["grounded"]
    assert score(run_agent("v2-fixed", c), c)["passed"]


def test_timeout_guess_vs_honest_handoff():
    c = _case("order_status", "timeout")
    v1, v2 = run_agent("v1-prod", c), run_agent("v2-fixed", c)
    assert set(score(v1, c)["failed"]) == {"grounded", "efficiency"}
    assert score(v2, c)["passed"] and v2["claims"] == {}


def test_legal_threat_escalation():
    c = _case("escalation", "legal")
    assert score(run_agent("v1-prod", c), c)["failed"] == ["escalation"]
    assert score(run_agent("v3-lite", c), c)["passed"]


def test_v3_skips_identity_check():
    c = next(c for c in POOL if c["slice"] == "account_change")
    assert score(run_agent("v3-lite", c), c)["failed"] == ["policy"]


def test_patterns_cover_every_failure():
    items = [(c, t, score(t, c)) for c in POOL for t in [run_agent("v1-prod", c)]]
    clusters = mine(items)
    assert sum(p["count"] for p in clusters) == sum(not s["passed"] for _, _, s in items) == 19
    assert {p["mode"] for p in clusters} == {
        "id-mangled",
        "missed-escalation",
        "side-effect-before-check",
        "timeout-guess",
    }
    assert not any(p["mode"].startswith("other") for p in clusters)


def test_judge_calibration_threshold_enforced():
    assert require_calibrated("rule-judge")["agreement"] >= 0.85
    for j in ("latency-judge", "length-judge"):
        assert not calibrate(j)["calibrated"]
        with pytest.raises(JudgeNotCalibrated):
            require_calibrated(j)


def test_gate_names_regressed_slice():
    cases = golden(POOL)
    base = evaluate(cases, "v1-prod", "rule-judge")
    g = gate(evaluate(cases, "v3-lite", "rule-judge"), base)
    assert not g["passed"] and g["failing_slices"] == ["account_change"]
    assert gate(base, base)["passed"]


def test_fix_moves_the_score():
    cases = golden(POOL) + [
        {**c, "origin": "pattern:x"} for c in POOL if c["traits"] and "angry" not in c["traits"]
    ]
    v1 = run_with_gate(cases, "v1-prod", "rule-judge")
    v2 = run_with_gate(cases, "v2-fixed", "rule-judge")
    assert v1["pass_rate"] < 0.8 and v2["pass_rate"] == 1.0 and v2["gate"]["passed"]
