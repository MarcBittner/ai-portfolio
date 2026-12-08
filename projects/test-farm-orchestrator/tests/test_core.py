from farm.data import seed_pools
from farm.detect import detect, noisy_tests
from farm.flaky import clusters, history
from farm.sim import pct, simulate, simulate_all


def pool(name):
    return next(p for p in seed_pools() if p.name == name)


def test_percentile_nearest_rank():
    assert pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95) == 10
    assert pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.50) == 5
    assert pct([], 0.95) == 0


def test_seed_run_has_3600_sessions():
    assert simulate_all(seed_pools())["sessions"] == 3600


def test_simulation_is_deterministic():
    assert simulate(pool("ios-sim")) == simulate(pool("ios-sim"))


def test_exact_numbers_for_fixtures():
    ios = simulate(pool("ios-sim"))
    assert (ios["wait_p95_s"], ios["boots"], ios["workers_used"]) == (339, 6, 12)
    assert ios["cost_month_usd"] == 7111.65
    gpu = simulate(pool("gpu-visual"))
    assert gpu["cost_month_usd"] == 6132.0 and gpu["utilization"] == 0.104
    assert simulate(pool("chromium-linux"))["wait_p95_s"] == 44


def test_warm_workers_remove_cold_waits():
    p = pool("chromium-linux")
    p.warm_min = p.max_workers
    assert simulate(p)["wait_p95_s"] == 0
    assert simulate(p)["boots"] == 0


def test_spot_discount_applies_but_not_to_ios():
    base = simulate(pool("android-emu"))["cost_month_usd"]
    p = pool("android-emu")
    p.spot_share = 1.0
    assert simulate(p)["cost_month_usd"] < base * 0.5
    i = pool("ios-sim")
    i.spot_share = 1.0
    assert simulate(i)["cost_month_usd"] == simulate(pool("ios-sim"))["cost_month_usd"]


def test_zero_workers_rejected():
    p = pool("gpu-visual")
    p.warm_min = p.max_workers = 0
    try:
        simulate(p)
    except ValueError as e:
        assert "max_workers is 0" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_five_planted_findings():
    got = {(f["id"], f["pool"]) for f in detect(seed_pools())}
    assert got == {("cold-start-tax", "chromium-linux"), ("queue-bottleneck", "ios-sim"),
                   ("idle-capacity", "gpu-visual"), ("flaky-image", "chromium-linux"),
                   ("flaky-density", "android-emu")}


def test_cold_start_vs_capacity_classification():
    ids = {f["pool"]: f["id"] for f in detect(seed_pools()) if f["id"] in
           ("cold-start-tax", "queue-bottleneck")}
    assert ids == {"chromium-linux": "cold-start-tax", "ios-sim": "queue-bottleneck"}


def test_flaky_clusters_exact():
    cs = {c["value"]: c for c in clusters(history(seed_pools()))}
    assert (cs["chromium-124"]["failures"], cs["chromium-124"]["runs"]) == (50, 103)
    assert (cs["high"]["failures"], cs["high"]["runs"]) == (39, 87)
    assert len(cs["chromium-124"]["tests"]) == 6 and len(cs["high"]["tests"]) == 4


def test_noisy_tests_not_clustered():
    assert noisy_tests(seed_pools()) == ["offline_sync", "search_facets"]


def test_history_replays_against_config():
    p = seed_pools()
    for x in p:
        if x.name == "chromium-linux":
            x.images = {"chromium-123": 32}
    assert all(c["value"] != "chromium-124" for c in clusters(history(p)))
