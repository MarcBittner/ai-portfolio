from ops_desk import data, gate, metrics, workflows


def setup_function():
    gate.reset()
    workflows.reset()


def test_log_is_deterministic():
    assert data.build() == data.CONVS
    assert len(data.CONVS) == 600


def test_policy_journeys_are_never_contained():
    assert all(not r["contained"] and r["reason"] == "policy_required" for r in data.CONVS if r["requires_person"])


def test_target_range_stays_under_ceiling():
    for j in metrics.journeys():
        assert j["target_range"][0] <= j["target_range"][1] <= j["ceiling"] + 1e-9
        if j["requires_person"]:
            assert j["monthly_value"] == 0


def test_wilson_interval_brackets_rate():
    lo, hi = metrics.wilson(50, 100)
    assert lo < 0.5 < hi


def test_gate_blocks_money_movement_and_csat_drop():
    assert gate.evaluate("CH-2")["verdict"] == "blocked"
    ch5 = gate.evaluate("CH-5")
    assert ch5["verdict"] == "blocked" and any(not c["ok"] for c in ch5["checks"])
    assert gate.evaluate("CH-3")["verdict"] == "blocked"


def test_gate_releases_safe_changes():
    assert gate.evaluate("CH-1")["verdict"] == "release"
    assert gate.evaluate("CH-4")["verdict"] == "release"


def test_release_and_rollback():
    ok = gate.simulate_release("CH-1")
    assert ok["status"] == "released" and gate.LIVE["version"] == ok["version"]
    live = gate.LIVE["version"]
    rb = gate.simulate_release("CH-4", inject_regression=True)
    assert rb["status"] == "rolled back" and rb["rolled_back"]["at_pct"] == 25
    assert gate.LIVE["version"] == live


def test_blocked_change_cannot_release():
    assert gate.simulate_release("CH-2")["ok"] is False


def test_every_case_waits_for_a_person():
    for c in workflows.CASES:
        r = workflows.run_case(c[0])
        assert r["steps"][-1]["who"] == "person" and r["needs_person"]
    assert all(a["state"] == "awaiting person" for a in workflows.AUDIT)


def test_decision_requires_a_run():
    assert workflows.decide("BD-101", True)["ok"] is False
    workflows.run_case("BD-101")
    assert workflows.decide("BD-101", True)["ok"] is True


def test_packet_validator_rejects_decisions():
    assert not workflows._packet_ok("BD-101 is approved and refunded", "BD-101", "not_mine", "x")
    assert workflows._packet_ok("BD-101 looks like not mine.", "BD-101", "not_mine", "x")


def test_process_framework_ranks_by_value():
    v = [p["annual_value"] for p in workflows.framework()]
    assert v == sorted(v, reverse=True)
