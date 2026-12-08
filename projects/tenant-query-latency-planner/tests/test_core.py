import math

from tqlp.data import KINDS, generate, validate
from tqlp.model import TIERS, erlang_c, min_workers, p99_ms, simulate
from tqlp.planner import plan


def run(kind):
    s = generate(kind)
    return s, plan(s["tenants"], s["workers"], s["budget"])


def test_erlang_c_known_values():
    assert math.isclose(erlang_c(1, 0.5), 0.5)
    assert math.isclose(erlang_c(2, 1.0), 1 / 3, rel_tol=1e-9)
    assert erlang_c(2, 2.0) == 1.0


def test_unstable_and_monotone():
    assert p99_ms(2, 10, 0.3) == math.inf
    assert p99_ms(6, 10, 0.3) > p99_ms(10, 10, 0.3)


def test_steady_keeps_pool():
    _, p = run("steady")
    assert p["strategy"] == "keep the shared pool" and not p["degraded"] and not p["rejected"]


def test_agent_burst_is_capped_and_isolated():
    s, p = run("agent-burst")
    assert p["layout"]["mode"] == "isolated" and "agent-sandbox" in p["cuts"]
    assert p["cuts"]["agent-sandbox"] == 7.5 and not p["misses"] and p["workers"] <= s["budget"]
    assert all(r["unstable"] for r in p["before"])


def test_region_loss_protects_gold_first():
    _, p = run("region-loss")
    rows = {r["name"]: r for r in p["rows"]}
    assert p["degraded"] and rows["retail-bi"]["ok"] and rows["finance-dash"]["ok"] and not rows["embedded-app"]["ok"]


def test_impossible_is_reported_not_hidden():
    _, p = run("impossible")
    assert p["degraded"] and "retail-bi" in p["misses"]


def test_every_ok_row_meets_its_target():
    for k in KINDS:
        _, p = run(k)
        for r in p["rows"]:
            assert r["ok"] == (r["p99_ms"] is not None and r["p99_ms"] <= TIERS[r["tier"]])


def test_min_workers_meets_target_and_one_less_does_not():
    t = generate("steady")["tenants"][0]
    c = min_workers(t)
    assert p99_ms(c, t["qps"], t["svc"]) <= TIERS[t["tier"]] < p99_ms(c - 1, t["qps"], t["svc"])


def test_simulator_agrees_with_conservative_formula():
    s = generate("steady")
    sim = simulate(s["tenants"], {"mode": "shared", "workers": 16})
    p = plan(s["tenants"], 16, 24)
    for r in p["rows"]:
        assert sim[r["name"]] <= r["p99_ms"] * 1.15


def test_validate_rejects_bad_input():
    good = generate("steady")
    assert validate(good)["workers"] == 16
    for bad in ({}, {**good, "workers": 50}, {**good, "tenants": []}, {**good, "tenants": [{"name": "a", "tier": "platinum", "qps": 1, "svc": 1}]},
                {**good, "tenants": [{"name": "a", "tier": "gold", "qps": -1, "svc": 1}]}):
        try:
            validate(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
