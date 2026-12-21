from __future__ import annotations

from copy import deepcopy

PLANS = {"small": (2, 8, 100), "medium": (4, 16, 500), "large": (8, 32, 1000)}

COMPONENTS = {
    "postgres": {
        "label": "PostgreSQL", "operator": "pg-operator", "kind": "PostgresCluster",
        "versions": {"14": "eol", "15": "ok", "16": "ok", "17": "ok"},
        "k8s": ("1.27", "1.31"), "ha_min": 2, "port": 5432, "lang": "Go",
    },
    "valkey": {
        "label": "Valkey", "operator": "valkey-operator", "kind": "ValkeyCluster",
        "versions": {"7.2": "ok", "8.0": "ok"},
        "k8s": ("1.28", "1.30"), "ha_min": 3, "port": 6379, "lang": "Go",
    },
    "kafka": {
        "label": "Apache Kafka", "operator": "kafka-operator", "kind": "KafkaCluster",
        "versions": {"3.6": "eol", "3.7": "ok", "3.8": "ok"},
        "k8s": ("1.27", "1.31"), "ha_min": 3, "port": 9092, "lang": "Java",
    },
    "clickhouse": {
        "label": "ClickHouse", "operator": "clickhouse-operator", "kind": "ClickHouseInstallation",
        "versions": {"24.3": "ok", "24.8": "ok"},
        "k8s": ("1.29", "1.31"), "ha_min": 2, "port": 8123, "lang": "Go",
    },
}

CLUSTERS = [
    {"name": "region-a-prod", "k8s": "1.29", "nodes": 12, "node_cpu": 16, "node_gb": 64, "used_cpu": 118, "used_gb": 470, "pool_size": 4},
    {"name": "region-b-prod", "k8s": "1.30", "nodes": 8, "node_cpu": 16, "node_gb": 64, "used_cpu": 60, "used_gb": 250, "pool_size": 4},
    {"name": "region-c-edge", "k8s": "1.31", "nodes": 4, "node_cpu": 8, "node_gb": 32, "used_cpu": 29, "used_gb": 100, "pool_size": 2},
]

SAMPLES = {
    "orders-db": {"team": "checkout", "component": "postgres", "plan": "medium", "version": "14", "replicas": 1,
                  "cluster": "region-a-prod", "env": "prod", "backups": False, "tls": False, "public": True},
    "events-bus": {"team": "analytics", "component": "kafka", "plan": "large", "version": "3.8", "replicas": 3,
                   "cluster": "region-b-prod", "env": "prod", "backups": True, "tls": True, "public": False},
    "session-cache": {"team": "identity", "component": "valkey", "plan": "small", "version": "8.0", "replicas": 3,
                      "cluster": "region-c-edge", "env": "prod", "backups": True, "tls": True, "public": False},
    "metrics-store": {"team": "observability", "component": "clickhouse", "plan": "large", "version": "24.8", "replicas": 2,
                      "cluster": "region-c-edge", "env": "prod", "backups": True, "tls": False, "public": False},
    "search-meta": {"team": "discovery", "component": "postgres", "plan": "small", "version": "16", "replicas": 3,
                    "cluster": "region-a-prod", "env": "prod", "backups": True, "tls": True, "public": False},
}


def sample_requests() -> dict[str, dict]:
    return {k: {"name": k, **deepcopy(v)} for k, v in SAMPLES.items()}


def get_cluster(name: str) -> dict:
    for c in CLUSTERS:
        if c["name"] == name:
            return c
    raise KeyError(name)


def vkey(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))
