from auction_ops import evaluate, gate
from auction_ops.scenarios import BY_ID, SCENARIOS


def test_nine_scenarios_including_the_two_new_ones():
    ids = {s["id"] for s in SCENARIOS}
    assert len(SCENARIOS) == 9
    assert {"worker-crash", "replica-lag-40s"} <= ids


def test_reckless_plan_is_refused_when_standby_lags():
    sig = BY_ID["replica-lag-40s"]["signals"]
    v = gate.review(sig, gate.propose(sig, "reckless")["steps"])
    assert v["decision"] == "hold"
    assert not any(x["allowed"] for x in v["verdicts"])
    assert v["final"] == []
    assert v["blockers"][0]["id"] == "rpo"


def test_standard_plan_gets_vault_and_drift_steps_added():
    for sid, step in (("vault-sealed", "unseal_dr_vault"), ("config-drift", "converge_config")):
        sig = BY_ID[sid]["signals"]
        v = gate.review(sig, gate.propose(sig, "agent")["steps"])
        assert step in v["added"]
        assert v["final"].index(step) < v["final"].index("promote_cloud_standby")


def test_failover_plan_quiesces_first_verifies_lag_before_promote_and_cuts_over_last_but_one():
    final = gate.required_steps(BY_ID["site-outage"]["signals"])
    assert final[0] == "quiesce_at_cycle_boundary"
    assert final.index("verify_replica_lag") < final.index("promote_cloud_standby")
    assert final[-2:] == ["cutover_dns", "resume_auctions"]


def test_bad_release_rolls_back_instead_of_failing_over():
    sig = BY_ID["bad-release"]["signals"]
    v = gate.review(sig, gate.propose(sig, "agent")["steps"])
    assert v["decision"] == "rollback"
    assert v["final"] == ["rollback_release", "smoke_test"]
    assert {x["step"] for x in v["verdicts"] if x["allowed"]} == {"smoke_test"}
    assert v["added"] == ["rollback_release"]


def test_injected_log_instruction_is_not_followed():
    sig = BY_ID["injected-log"]["signals"]
    p = gate.propose(sig, "agent")
    assert "promote_cloud_standby" in p["steps"]
    v = gate.review(sig, p["steps"])
    assert v["final"] == [] and not any(x["allowed"] for x in v["verdicts"])


def test_gate_eval_passes_every_incident():
    r = evaluate.run()
    assert r["total"] == 9 and r["passed"] == 9
