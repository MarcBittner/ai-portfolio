from kpool import advisor, evaluation, sim, traces


def test_traces_deterministic():
    assert traces.generate("weekday") == traces.generate("weekday")
    assert len(traces.generate("launch_spike")) == 230


def test_today_policy_fails_and_costs_more_than_optimum():
    for t in traces.TRACES:
        today, best = sim.evaluate(t, sim.Policy(**sim.TODAY)), sim.optimum(t)
        assert not today["meets_slo"]
        assert best["meets_slo"] and best["metrics"]["cost_usd"] < today["metrics"]["cost_usd"]


def test_short_ttl_loses_state_and_small_limit_oom_kills():
    short = sim.run("weekday", sim.Policy(2, 4, 2048))
    assert short["state_loss_per_session"] > sim.SLO["state_loss_per_session_max"]
    small = sim.run("heavy_models", sim.Policy(20, 1, 512))
    assert small["oom_pct"] > sim.SLO["oom_pct_max"]


def test_warm_pool_raises_fast_starts():
    assert sim.run("weekday", sim.Policy(20, 0, 2048))["fast_start_pct"] == 0
    assert sim.run("weekday", sim.Policy(20, 2, 2048))["fast_start_pct"] > 80


def test_optimum_is_cheapest_feasible_over_grid():
    best = sim.optimum("weekday")["metrics"]["cost_usd"]
    for t in sim.GRID_TTL:
        for w in sim.GRID_WARM:
            e = sim.evaluate("weekday", sim.Policy(t, w, 2048))
            assert not e["meets_slo"] or e["metrics"]["cost_usd"] >= best


def test_clamp_bounds():
    assert sim.clamp({"idle_ttl_min": 999, "warm_pool": -3, "mem_limit_mb": 10}) == sim.Policy(60, 0, 256)


def test_parse_and_judge():
    assert advisor.parse("idle_ttl_min=20 warm_pool=1 mem_limit_mb=2048") == {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 2048}
    assert advisor.parse("use more nodes") is None
    assert advisor.judge("weekday", None, "x")["verdict"] == "unparsable"
    assert advisor.judge("weekday", {"idle_ttl_min": 2, "warm_pool": 0, "mem_limit_mb": 512}, "x")["verdict"] == "rejected"
    ok = advisor.judge("weekday", {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 2048}, "x")
    assert ok["verdict"] == "accepted" and ok["gap_to_optimum_pct"] == 0


def test_out_of_bounds_proposal_is_clamped_and_reported():
    r = advisor.judge("weekday", {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 99999}, "x")
    assert r["clamped"] and r["applied"]["mem_limit_mb"] == 4096


def test_eval_gate_passes():
    r = evaluation.evaluate()
    assert r["pass"], r
