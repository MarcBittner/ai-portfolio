from terraform_modules_state_org_planner import evaluate


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["passed"] is True
    assert r["findings"]["precision"] >= 0.95 and r["findings"]["recall"] >= 0.95
    assert r["blocked_shortcut"]["accuracy"] == 1.0
    assert r["converged"] >= 0.95
