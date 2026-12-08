from dataclasses import replace

from devicefleet import capacity, sim


def test_default_passes_steady_and_fails_the_rest():
    assert sim.run("steady", sim.DEFAULT)["pass"]
    for sc in ("launch", "growth", "hostloss"):
        assert not sim.run(sc, sim.DEFAULT)["pass"]


def test_sim_is_deterministic():
    a, b = sim.run("launch", sim.DEFAULT), sim.run("launch", sim.DEFAULT)
    assert a == b


def test_more_hosts_never_worse():
    small = sim.run_pool("ios-sim", "launch", sim.DEFAULT)
    big = sim.run_pool("ios-sim", "launch", replace(sim.DEFAULT, ios_hosts=16))
    assert big["p95_wait_s"] <= small["p95_wait_s"] and big["failed_pct"] <= small["failed_pct"]


def test_warm_pool_cuts_cold_boots():
    cold = sim.run_pool("mac-build", "steady", replace(sim.DEFAULT, warm_pct=0))
    warm = sim.run_pool("mac-build", "steady", replace(sim.DEFAULT, warm_pct=40))
    assert warm["cold_pct"] < cold["cold_pct"] and warm["p95_wait_s"] <= cold["p95_wait_s"]


def test_zero_queue_cap_rejects_instead_of_waiting():
    r = sim.run_pool("ios-sim", "launch", replace(sim.DEFAULT, queue_cap=0))
    assert r["rejected"] > 0 and r["timed_out"] == 0


def test_validate_bounds():
    plan, errs = sim.validate({"ios_hosts": 99})
    assert plan is None and "ios_hosts=99" in errs[0]
    assert sim.validate({"ios_hosts": 2.5})[1]
    assert sim.validate({"warm_pct": True})[1]
    assert sim.validate({})[0] == sim.DEFAULT


def test_erlang_sanity():
    assert capacity.p_wait_over(10, 12, 30, 360) == 1.0
    assert capacity.p_wait_over(40, 10, 30, 360) < 1e-6
    assert capacity.slots_needed("ios-sim") > capacity.erlangs("ios-sim")


def test_model_within_one_host_of_sim():
    for r in capacity.model_vs_sim():
        assert 0 <= r["sim_hosts"] - r["erlang_hosts"] <= 1, r


def test_tuner_plan_passes_and_costs_more_under_stress():
    t = capacity.tune("launch")
    assert t["found"] and t["result"]["pass"]
    assert t["result"]["cost_h"] > sim.run("launch", sim.DEFAULT)["cost_h"]


def test_roadmap_orders_by_urgency_and_flags_late():
    rows = capacity.roadmap(25)
    keys = [r["order_by_month"] for r in rows]
    assert keys == sorted(keys)
    assert any(r["late"] for r in rows)
    assert all(r["breach_month"] is None for r in capacity.roadmap(0))


def test_memo_check_rejects_invented_ids_and_numbers():
    fs = capacity.findings("launch", 25)
    assert capacity.verify_memo(capacity.offline_memo(fs), fs)["valid"]
    assert not capacity.verify_memo("1. Order 99 hosts now [F1]", fs)["valid"]
    assert not capacity.verify_memo("1. Order hosts now [F42]", fs)["valid"]
    assert not capacity.verify_memo("1. Order hosts now", fs)["valid"]
    assert not capacity.verify_memo("", fs)["valid"]
