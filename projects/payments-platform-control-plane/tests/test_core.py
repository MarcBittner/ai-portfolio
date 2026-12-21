import pytest

from payments_platform import advise, data, diagnose, goldenpath, sim


def test_seed_platform_metrics():
    env = data.seed_env()
    m = sim.metrics(env)
    assert m["eks_version"] == "1.29" and m["support_days"] == 41
    assert m["crdb_azs"] == 2 and m["crdb_skew_pct"] == 47
    assert m["kafka_partitions"] == 6 and m["kafka_max_lag"] == 41200
    assert m["temporal_workers"] == 2 and m["temporal_backlog"] == 14200
    assert m["redis_shards"] == 1 and m["redis_conn_pct"] == 82
    assert m["ci_minutes"] == 22.7 and m["open_tickets"] == 10


def test_seed_findings_and_blocked_upgrade():
    fs = advise.findings(data.seed_env())
    ids = {f["id"] for f in fs}
    assert len(fs) == 10
    assert {"eks_scale", "crdb_zone", "redis_shards", "kafka_scale", "temporal_workers",
            "ci_supply_chain", "ci_speed", "upgrade:1.30"} <= ids
    assert {"iac_handover:risk-scoring", "iac_handover:settlement-worker"} <= ids
    up = next(f for f in fs if f["id"] == "upgrade:1.30")
    assert up["blast"]["blocked"] and up["alternative"]["id"] == "addon:vpc-cni:1.18.3"


def test_converge_clears_everything_and_burst_passes():
    env = data.seed_env()
    assert sim.burst(env)["verdict"] == "FAIL"
    end, steps = advise.converge(env)
    assert advise.findings(end) == []
    assert len(steps) == 13
    b = sim.burst(end)
    assert b["verdict"] == "PASS" and b["p99_ms"] <= 120 and b["dropped_pct"] == 0
    assert sim.ci_minutes(end) <= 12


def test_version_skew_check():
    env = data.seed_env()
    assert not advise.blast(env, "upgrade:1.31")["checks"][0]["ok"]


def test_kafka_rescale_spreads_lag_under_limit():
    env = sim.apply_change(data.seed_env(), "kafka_scale")
    k = env["kafka"]
    assert k["partitions"] == 24 and k["min_insync_replicas"] == 2
    assert len(k["lag_per_partition"]) == 24
    assert max(k["lag_per_partition"]) <= 12000
    assert sum(k["lag_per_partition"]) == 45090


def test_eks_scale_clears_latency_and_drops():
    env = data.seed_env()
    after = sim.apply_change(env, "eks_scale")
    b0, b1 = sim.burst(env), sim.burst(after)
    assert b0["dropped_pct"] == 5.0 and b1["dropped_pct"] == 0.0
    assert b1["p99_ms"] < b0["p99_ms"]
    assert b1["verdict"] == "FAIL"  # other stages still need fixing


def test_redis_shards_check_reports_connections():
    env = data.seed_env()
    chk = next(c for c in advise.blast(env, "redis_shards")["checks"] if c["rule"] == "connections")
    assert chk["ok"] and "27.3%" in chk["detail"]


def test_goldenpath_renders_terraform_and_pulumi():
    r = goldenpath.render({"service": "card-auth-api", "team": "payments", "rps": 400, "p99_ms": 80,
                           "engine": "terraform",
                           "features": ["cockroachdb", "kafka", "temporal", "redis"]})
    assert r["ok"] and all(c["ok"] for c in r["checks"])
    assert 'module "card_auth_api"' in r["terraform"]
    assert "payments-service?ref=v5" in r["terraform"]
    assert "partitions          = 8" in r["terraform"]
    assert "PaymentsService(" in r["pulumi"] and "service='card-auth-api'" in r["pulumi"]
    assert "team: payments" in r["manifest"]
    assert r["sizing"]["replicas_min"] == 7 and r["sizing"]["redis_shards"] == 3


def test_goldenpath_rejects_bad_input():
    with pytest.raises(ValueError):
        goldenpath.render({"service": "Bad Name!", "team": "payments", "rps": 100, "p99_ms": 80})
    with pytest.raises(ValueError):
        goldenpath.render({"service": "card-auth-api", "team": "payments", "rps": 0, "p99_ms": 80})
    r = goldenpath.render({"service": "batch", "team": "risk", "rps": 40, "p99_ms": 10, "engine": "pulumi",
                           "features": ["kafka"]})
    assert not r["ok"]
    assert next(c for c in r["checks"] if c["rule"] == "latency budget")["ok"] is False


def test_plan_replacing_a_stateful_resource_is_flagged():
    p = diagnose.parse_plan(diagnose.SAMPLES["ledger-plan"]["plan"])
    assert (p["add"], p["change"], p["destroy"]) == (1, 1, 1)
    assert p["stateful_replace"] == ["kubernetes_persistent_volume_claim.cockroach-data-0"]


def test_pulumi_preview_parse():
    plan = "Resources:\n  + 1 to create\n  ~ 1 to update\n  - 1 to delete\n  +- aws_elasticache_replication_group.sessions\n"
    p = diagnose.parse_plan(plan)
    assert (p["add"], p["change"], p["destroy"]) == (1, 1, 1)
    assert p["stateful_replace"] == ["aws_elasticache_replication_group.sessions"]


@pytest.mark.parametrize("key,cause", [
    ("auth-503", "redis_maxclients"),
    ("settlement-lag", "temporal_starved"),
    ("ledger-plan", "plan_replaces_stateful"),
    ("kafka-backlog", "kafka_partition_skew"),
    ("cockroach-retry", "cockroach_hotspot"),
    ("eks-oom", "eks_oom"),
    ("irsa-rollout", "irsa_denied"),
])
def test_samples_diagnosed(key, cause):
    s = diagnose.SAMPLES[key]
    d = diagnose.diagnose(s["logs"], s["plan"])
    assert d["cause"] == cause and d["fix"]
    if key == "kafka-backlog":
        assert [e["line"] for e in d["evidence"]] == [2, 3]


def test_benign_warnings_give_no_cause():
    d = diagnose.diagnose(
        "card-auth-api INFO redis: pool healthy\nledger-svc INFO transaction committed\n"
        "kubelet INFO memory usage 310Mi of 512Mi, no OOM events\n# max number of clients reached note")
    assert d["cause"] is None and d["evidence"] == []
