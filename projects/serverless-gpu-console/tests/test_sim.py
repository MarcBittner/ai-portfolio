from gpu_console import sim
from gpu_console.sim import Config, simulate

TPL = sim.TEMPLATES["chat-llm"]


def test_trace_is_deterministic():
    assert sim.make_trace("bursty", 7, 6.0) == sim.make_trace("bursty", 7, 6.0)
    assert sim.make_trace("bursty", 7, 6.0) != sim.make_trace("bursty", 8, 6.0)


def test_first_job_on_scale_to_zero_is_cold():
    r = simulate([(10.0, 3.0)], Config(0, 2, 5), TPL)
    assert r.cold_starts == 1 and r.jobs[0].cold
    assert r.jobs[0].total_s == TPL.cold_start_s + 3.0


def test_min_worker_is_warm_and_billed_all_horizon():
    r = simulate([(10.0, 3.0)], Config(1, 2, 5), TPL)
    assert r.cold_starts == 0
    assert r.billed_s == sim.HORIZON_S


def test_idle_timeout_keeps_worker_between_close_jobs():
    close = simulate([(10.0, 3.0), (20.0, 3.0)], Config(0, 1, 30), TPL)
    far = simulate([(10.0, 3.0), (200.0, 3.0)], Config(0, 1, 30), TPL)
    assert close.cold_starts == 1 and far.cold_starts == 2


def test_queueing_when_workers_capped():
    r = simulate([(0.0, 10.0), (1.0, 10.0)], Config(1, 1, 5), TPL)
    assert r.jobs[1].queue_s > 0 and r.cold_starts == 0


def test_cost_matches_rate_card():
    r = simulate([(10.0, 3.0)], Config(0, 1, 5), TPL)
    assert abs(r.billed_s - (TPL.cold_start_s + 3.0 + 5)) < 1e-6
    assert abs(r.cost - r.billed_s * TPL.price_per_s) < 1e-9


def test_config_validation():
    assert Config(0, 3, 5).valid() is None
    assert Config(0, 500, 5).valid()
    assert Config(2, 1, 5).valid()
    assert Config(0, 3, 0).valid()


def test_rank_prefers_cheapest_slo_meeting():
    tr = sim.make_trace("steady", 11, TPL.exec_s)
    ranked, ok = sim.rank(tr, TPL)
    assert ok and all(r.p95_s <= TPL.slo_p95_s for _, r in ranked)
    assert ranked[0][1].cost <= ranked[1][1].cost
    assert all(c.workers_max <= sim.MAX_WORKERS_QUOTA for c, _ in ranked)
