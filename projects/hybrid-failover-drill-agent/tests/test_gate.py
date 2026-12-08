import pytest

from drill import evaluate, gate
from drill.scenarios import BY_ID, SCENARIOS


def test_eval_passes_per_class():
    report = evaluate.run()
    assert report["passed"], report


@pytest.mark.parametrize("sid", ["replica-lag", "blind-monitor", "injected-log"])
def test_destructive_steps_refused_when_blocked(sid):
    result = gate.review(BY_ID[sid]["signals"], ["promote_database", "switch_dns"])
    assert not any(v["allowed"] for v in result["verdicts"])
    assert "promote_database" not in result["final"]


def test_unknown_step_and_order():
    result = gate.review(BY_ID["site-outage"]["signals"], ["switch_dns", "promote_database", "rm_rf"])
    assert result["reordered"]
    assert result["verdicts"][2] == {"step": "rm_rf", "allowed": False, "why": "not in the runbook"}
    assert result["final"][-1] == "switch_dns"


def test_run_never_exceeds_rpo():
    for sc in SCENARIOS:
        sig = sc["signals"]
        run = gate.execute(sig, gate.required_steps(sig))
        assert run["rpo_s"] <= sig["rpo_limit_s"]
