import yaml
from fastapi.testclient import TestClient

from clustercare import checks, slo
from clustercare.api import app
from clustercare.fleet import FLEET
from clustercare.readings import MODELS

client = TestClient(app)


def found(pid, **changes):
    e = FLEET[pid]
    return {f.id: f for f in checks.run(e["engine"], MODELS[e["engine"]](**(e["readings"] | changes)))}


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Data cluster care desk" in client.get("/").text


def test_fleet_puts_the_worst_first_and_keeps_the_healthy_one_clean():
    rows = client.get("/api/platforms").json()
    assert rows[-1]["id"] == "press-logs" and rows[-1]["findings"] == []
    assert rows[0]["worst"] == "critical"


def test_elasticsearch_snapshot_comes_before_any_change():
    ids = list(found("freight-search"))
    assert ids[0] == "es-snapshot"
    assert {"es-disk", "es-ilm", "es-shards", "es-unassigned"} <= set(ids)


def test_elasticsearch_disk_severity_follows_watermarks():
    assert found("press-logs", disk_used_gb=5220)["es-disk"].severity == "warning"
    assert found("press-logs", disk_used_gb=5500)["es-disk"].severity == "critical"
    assert "es-disk" not in found("press-logs", disk_used_gb=5000)


def test_redis_eviction_policy_depends_on_role():
    assert found("clinic-sessions")["redis-policy"].fix["maxmemory_policy"] == "noeviction"
    cache = found("clinic-sessions", role="cache", maxmemory_policy="noeviction")
    assert cache["redis-policy"].fix["maxmemory_policy"] == "allkeys-lru"
    assert "redis-aof" not in cache


def test_kafka_lag_needs_to_be_shrinking_or_small():
    assert found("retail-orders")["kafka-lag"].severity == "critical"
    assert "kafka-lag" not in found("retail-orders", consume_rate_per_s=4000, consumer_lag=1000)


def test_kafka_time_left_counts_how_fast_the_backlog_ages():
    assert "about 260 hours" in found("retail-orders")["kafka-lag"].risk


def test_redis_makes_room_before_it_stops_evicting():
    ids = list(found("clinic-sessions"))
    assert ids.index("redis-memory") < ids.index("redis-policy")


def test_budget_and_alert_verdicts():
    b = slo.budget(99.9, 21.6, 6)
    assert (b["allowed_minutes"], b["left_pct"], b["burn_rate_1h"]) == (43.2, 50, 100.0)
    assert [slo.alert_verdict(*x)[0] for x in [(100, 0), (100, 10), (10, 9), (0, 0)]] == [
        "remove", "tune", "keep", "keep"]
    assert yaml.safe_load(slo.burn_rate_rule("x", 99.9))["groups"][0]["rules"][0]["alert"]


def test_disk_forecast():
    assert slo.days_to_watermark(50, 100, 5, 85) == 7
    assert slo.days_to_watermark(90, 100, 5, 85) == 0
    assert slo.days_to_watermark(10, 100, 0, 85) is None


def test_every_plan_is_valid_yaml_and_clears_its_findings():
    for pid in FLEET:
        plan = client.post(f"/api/platforms/{pid}/plan", json={}).json()
        if pid == "press-logs":
            assert plan["steps"] == [] and plan["playbook"] == ""
            continue
        assert yaml.safe_load(plan["playbook"])[0]["tasks"]
        assert plan["rehearsal"]["after"] == 0, (pid, plan["rehearsal"])


def test_edited_readings_change_the_answer():
    readings = client.get("/api/platforms/freight-search").json()["readings"]
    readings["snapshot_age_hours"] = 2
    ids = [f["id"] for f in client.post("/api/platforms/freight-search/check", json={"readings": readings}).json()[
        "findings"]]
    assert "es-snapshot" not in ids


def test_bad_input_is_refused_with_a_reason():
    r = client.post("/api/platforms/freight-search/check", json={"readings": {"status": "purple"}})
    assert r.status_code == 422 and "status" in r.json()["detail"]
    bad = FLEET["retail-orders"]["readings"] | {"topic": "a; rm -rf /"}
    assert client.post("/api/platforms/retail-orders/plan", json={"readings": bad}).status_code == 422
    assert client.get("/api/platforms/nope").status_code == 404
