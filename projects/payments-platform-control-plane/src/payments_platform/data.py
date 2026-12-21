"""The synthetic card-processing platform. All names, counts and prices are fictional."""

from __future__ import annotations

import copy
from typing import Any

POLICY = {
    "p99_slo_ms": 120.0,
    "peak_rps": 300.0,
    "burst_multiplier": 4.0,
    "max_key_age_days": 90,
    "max_node_pct": 60,
    "max_lease_skew_pct": 40,
    "max_kafka_lag": 12000,
    "min_kafka_partitions": 24,
    "min_temporal_workers": 6,
    "max_temporal_backlog": 5000,
    "min_redis_shards": 3,
    "max_redis_conn_pct": 70,
    "ci_target_min": 12.0,
    "min_eks_hpa_max": 60,
    "min_eks_node_max": 36,
    "min_azs": 3,
}

REQUIRES = {
    "1.30": {"vpc-cni": "1.18.3", "coredns": "1.11.3", "ebs-csi": "1.30.0"},
    "1.31": {"vpc-cni": "1.18.5", "coredns": "1.11.5", "ebs-csi": "1.31.0"},
}
SUPPORT_DAYS = {"1.29": 41, "1.30": 420, "1.31": 700}


def seed_env() -> dict[str, Any]:
    return {
        "name": "Card platform (synthetic)",
        "policy": dict(POLICY),
        "eks": {
            "version": "1.29",
            "support_days": SUPPORT_DAYS["1.29"],
            "hpa_max": 40,
            "addons": {"vpc-cni": "1.15.0", "coredns": "1.11.1", "ebs-csi": "1.28.0"},
            "nodegroups": [
                {"id": "ng-api", "nodes": 12, "max_nodes": 24},
                {"id": "ng-workers", "nodes": 8, "max_nodes": 16},
                {"id": "ng-system", "nodes": 3, "max_nodes": 3},
            ],
        },
        "cockroach": {
            "nodes": 4,
            "replicas": 3,
            "azs": {"us-east-1a": 2, "us-east-1b": 2, "us-east-1c": 0},
            "lease_skew_pct": 47,
            "range_size_pct": 88,
            "p99_ms": 31.0,
        },
        "kafka": {
            "brokers": 3,
            "topic": "card-auth-events",
            "partitions": 6,
            "replication_factor": 3,
            "min_insync_replicas": 1,
            "lag_per_partition": [41200, 900, 850, 780, 720, 640],
            "consumer_groups": 3,
            "producer_p99_ms": 6.0,
        },
        "temporal": {
            "task_queue": "card-settlement",
            "workers": 2,
            "backlog": 14200,
            "backlog_rate_per_min": 310,
            "activity_p99_ms": 85.0,
            "retention_days": 1,
            "rate_limit_per_sec": 0,
        },
        "redis": {
            "cluster_mode": False,
            "shards": 1,
            "replicas": 1,
            "node": "cache.r7g.large",
            "max_clients": 65000,
            "conn_pct": 82,
            "hit_pct": 94.0,
            "p99_ms": 3.5,
        },
        "cicd": {
            "workflow": "release.yml",
            "runner_pool": 4,
            "cache": False,
            "unit_shards": 4,
            "scan_parallel": False,
            "smoke_e2e": False,
            "static_keys": [
                {"name": "RELEASE_AWS_KEY", "age_days": 412},
                {"name": "ECR_PUSH_KEY", "age_days": 275},
            ],
            "artifacts_30d": 30,
            "signed_30d": 0,
            "oidc": False,
            "in_flight": False,
            "dry_run_ok": True,
        },
        "goldenpath": {
            "modules": [
                {"name": "payments-service", "engine": "terraform", "latest": "v5"},
                {"name": "workflow-worker", "engine": "pulumi", "latest": "v4"},
            ],
            "ownership": {"payments": True, "ledger": True, "risk": False, "settlement": False},
            "services": [
                {"service": "card-auth-api", "team": "payments", "module": "payments-service",
                 "version": "v5", "engine": "terraform", "tickets": 0},
                {"service": "ledger-svc", "team": "ledger", "module": "payments-service",
                 "version": "v5", "engine": "terraform", "tickets": 0},
                {"service": "risk-scoring", "team": "risk", "module": "payments-service",
                 "version": "hand-rolled", "engine": "terraform", "tickets": 5},
                {"service": "settlement-worker", "team": "settlement", "module": "workflow-worker",
                 "version": "v2", "engine": "pulumi", "tickets": 5},
            ],
            "ticket_wait_days": 3.4,
        },
    }


def clone(env: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(env)
