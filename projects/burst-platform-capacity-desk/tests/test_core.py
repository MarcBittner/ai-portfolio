from fastapi.testclient import TestClient

from burst_desk import capacity, ci, iac
from burst_desk.api import app

c = TestClient(app)


def test_normal_load_is_healthy():
    assert capacity.evaluate(capacity.PLATFORM, 1.0)["ok"]


def test_payday_breaks_crdb_hot_range_and_kafka_is_consumer_bound():
    r = capacity.evaluate(capacity.PLATFORM, 4.0)
    util = {s["stage"]: s["utilisation"] for s in r["stages"]}
    assert util["crdb"] >= 1.0 and not r["ok"]
    assert capacity.capacity("kafka", capacity.PLATFORM) == 8 * 300


def test_plan_fixes_payday_and_marks_hash_sharding():
    d = c.get("/api/burst?scenario=payday").json()
    assert d["after"]["ok"] and not d["before"]["ok"]
    assert any(ch["to"] == "hash-sharded index on ledger_id" for ch in d["changes"])


def test_retry_storm_is_unresolved_and_advises_shedding():
    d = c.get("/api/burst?scenario=outage-retry-storm").json()
    assert d["unresolved"] and "load shedding" in d["advice"]


def test_spec_renders_both_and_policy_refuses_bad_owner():
    good = {"name": "refund-ledger", "owner": "ledger", "replicas": 6, "database": True,
            "topic_partitions": 12, "consumers": 12}
    d = c.post("/api/spec", json=good).json()
    assert d["ok"] and 'module "refund-ledger"' in d["terraform"] and "PavedService(" in d["pulumi"]
    bad = c.post("/api/spec", json={**good, "owner": "ops", "consumers": 20}).json()
    assert not bad["ok"] and sum(not x["ok"] for x in bad["checks"]) == 2


def test_spec_rejects_bad_name():
    assert c.post("/api/spec", json={"name": "X", "owner": "ledger", "replicas": 3}).status_code == 422


def test_ci_gets_under_ten_minutes_and_shards_unit():
    d = ci.optimise()
    assert d["before_min"] > 10 and d["within_budget"] and d["shards"]["unit"] >= 5
    assert max(d["stage_minutes_after"][k] for k in d["shards"]) <= 3.0


def test_critical_path_follows_dependencies():
    total, path = ci.critical_path({k: v["min"] for k, v in ci.STAGES.items()})
    assert path[0] == "checkout" and path[-1] == "deploy-staging" and total == 0.3 + 4.5 + 14 + 9 + 3


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "burst-platform-capacity-desk" in c.get("/").text
    assert iac.expansion(iac.ServiceSpec(name="abc", owner="ledger", replicas=3))
