import pytest

from ciengage import data, engine


@pytest.fixture(scope="module")
def plans():
    return {cid: engine.full(data.get(cid)) for cid in data.CUSTOMERS}


def test_replay_reproduces_recorded_history():
    for cid in data.CUSTOMERS:
        c = data.get(cid)
        sim = engine.simulate(c)
        assert all(abs(sim["dur"][r["id"]] - r["obs_dur"]) < 1e-6 for r in c["runs"])


def test_percentile():
    assert engine.pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95) == 10
    assert engine.pct([], 0.5) == 0.0


def test_more_agents_never_slow_the_replay():
    c = data.get("orchard")
    small = engine.simulate(c, queues={"default": {"agents": 8}})
    large = engine.simulate(c, queues={"default": {"agents": 24}})
    assert large["per"]["app-ci"]["wait_p95"] <= small["per"]["app-ci"]["wait_p95"]


def test_sharding_cuts_step_time_but_adds_overhead():
    c = data.get("orchard")
    base = engine.simulate(c, queues={"default": {"agents": 48}})
    sharded = engine.simulate(c, queues={"default": {"agents": 48}}, shards={("app-ci", "unit-tests"): 4})
    assert sharded["per"]["app-ci"]["p50"] < base["per"]["app-ci"]["p50"]
    assert sharded["step_p95"][("app-ci", "unit-tests")] > engine.SHARD_OVERHEAD


def test_findings_per_customer(plans):
    types = {cid: {f["type"] for f in p["findings"]} for cid, p in plans.items()}
    assert types["orchard"] == {"queue_starvation", "serial_step", "retry_waste", "idle_pool"}
    assert types["quarry"] == set()
    assert all(f["source"] for p in plans.values() for f in p["findings"])


def test_clean_customer_is_ready_with_numbers_from_the_replay(plans):
    p = plans["orchard"]
    assert p["status"] == "ready" and p["decision"]["verdict"] == "proceed"
    e = p["estimate"]
    assert e["cost_after"] < e["cost_before"] and all(x["after_p95"] < 0.6 * x["before_p95"] for x in e["pipelines"])
    assert all(k["met"] for k in p["criteria"])
    assert {a["name"] for a in p["artifacts"]} == {"app-ci.yml", "api-ci.yml", "queues.yml"}


def test_broken_customer_is_blocked_with_one_grouped_cause(plans):
    p = plans["tessera"]
    assert p["status"] == "blocked" and p["decision"]["verdict"] == "proceed_after_fix"
    assert [d["cause"] for d in p["diagnosis"]] == ["tool_missing_on_queue"]
    d = p["diagnosis"][0]
    assert d["fix_id"] == "tool:build:docker" and len(d["evidence"]) == 3 and "docker: command not found" in d["evidence"][0]


def test_applying_the_fix_makes_it_ready():
    p = engine.full(data.get("tessera", ["tool:build:docker"]))
    assert p["status"] == "ready" and not p["diagnosis"]


def test_no_gap_means_decline_and_nothing_generated(plans):
    p = plans["quarry"]
    assert p["decision"]["verdict"] == "decline" and p["artifacts"] == [] and p["status"] == "none"


def test_not_ready_unless_the_validator_passes():
    for kind, kw in [("drop_artifacts", {"step": "unit-tests"}), ("remove_env", {"queue": "default", "name": "REGISTRY_TOKEN"}),
                     ("typo_queue", {"step": "lint", "to": "nope"}), ("timeout", {"step": "unit-tests", "minutes": 3})]:
        p = engine.full(data.mutate(data.get("orchard"), kind, **kw))
        assert p["status"] == "blocked" and p["diagnosis"], kind
        assert not p["criteria"][-1]["met"]


def test_every_cause_carries_a_fix_that_clears_it():
    c = data.mutate(data.get("orchard"), "typo_queue", step="lint", to="nope")
    p = engine.full(c)
    assert p["diagnosis"][0]["cause"] == "queue_unknown"
    assert engine.full(data.get("orchard", [p["diagnosis"][0]["fix_id"]])) ["status"] == "ready"
    c = data.mutate(data.get("orchard"), "quota", queue="default", n=8)
    q = engine.full(c)
    assert q["diagnosis"][0]["cause"] == "quota_ceiling"
    fixed = data.mutate(data.get("orchard", [q["diagnosis"][0]["fix_id"]]), "budget", pct=100)
    assert engine.full(fixed)["status"] == "ready"


def test_stale_history_is_flagged_and_refresh_clears_it():
    c = data.mutate(data.get("orchard"), "stale_history", queue="default", agents=22)
    p = engine.full(c)
    assert [d["cause"] for d in p["diagnosis"]] == ["history_stale"]
    data.apply_fix(c, "history:refresh")
    assert engine.full(c)["status"] == "ready"


def test_budget_deal_breaker_declines():
    p = engine.full(data.mutate(data.get("orchard"), "budget", pct=15))
    assert p["decision"]["verdict"] == "decline" and "deal-breaker" in p["decision"]["why"]


def test_bad_fix_raises():
    with pytest.raises(ValueError):
        data.get("orchard", ["bogus:x"])


@pytest.mark.parametrize("text,route", [
    ("Run a workshop for our team", "route_out"), ("Migrate 200 jobs", "route_out"), ("Quarantine flaky tests", "product_gap"),
    ("Make the tests faster", "in_scope"), ("Add GPU agents", "change_request"), ("Weekly hourly support", "route_out")])
def test_ask_routing(plans, text, route):
    c = data.get("orchard")
    assert engine.classify_text(text, c, plans["orchard"]["findings"])["route"] == route


def test_change_request_prices_hours(plans):
    r = engine.classify_text("Add arm64 runners", data.get("orchard"), plans["orchard"]["findings"])
    assert r["route"] == "change_request" and r["hours"] == 24


def test_product_gap_names_other_customers(plans):
    r = engine.classify_text("Quarantine flaky tests", data.get("orchard"), plans["orchard"]["findings"])
    assert set(r["seen_in"]) == {"Tessera Payments", "Quarry Analytics"}
