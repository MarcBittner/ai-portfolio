"""The made-up platform a request is measured against, its unit prices, and three sample requests."""

CLUSTER = {
    "brokers": 6, "zones": 3, "disk_gb": 4000, "disk_used_gb": 2100, "disk_limit_pct": 80,
    "net_mb_s": 250, "net_in_mb_s": 55, "net_out_mb_s": 100, "net_limit_pct": 80,
}
NODES = {"count": 12, "zones": 3, "vcpu": 8, "mem_gib": 30, "requested_vcpu": 52, "requested_mem_gib": 190}
PRICES = {"storage_gb_month": 0.10, "cross_zone_gb": 0.02, "vcpu_month": 28.0, "mem_gib_month": 3.5}

_BASE = {
    "team": "billing", "topic": "billing.invoices.issued.v1", "peak_mb_s": 6.0, "avg_mb_s": 1.5, "message_kb": 2.0,
    "consumer_groups": 2, "consumer_mb_s_per_partition": 2.0, "partitions": 6, "replication_factor": 3,
    "min_insync_replicas": 2, "acks": "all", "retention_hours": 72, "schema_check": "backward", "pods": 3,
    "max_pods": 6, "cpu_per_pod": 0.5, "mem_gib_per_pod": 1.0, "iam": "this-topic", "availability_slo": 99.9,
}

SAMPLES = {
    "orders": {"label": "Checkout: order events (has problems)", "request": _BASE | {
        "team": "checkout", "topic": "orders", "peak_mb_s": 30.0, "avg_mb_s": 8.0, "message_kb": 4.0,
        "consumer_groups": 3, "partitions": 6, "replication_factor": 2, "min_insync_replicas": 1, "acks": "1",
        "schema_check": "none", "pods": 4, "max_pods": 24, "cpu_per_pod": 1.0, "mem_gib_per_pod": 2.0,
        "iam": "all-kafka", "availability_slo": 99.95}},
    "clickstream": {"label": "Growth: clickstream (too big to keep)", "request": _BASE | {
        "team": "growth", "topic": "growth.web.clicks.v1", "peak_mb_s": 45.0, "avg_mb_s": 18.0, "message_kb": 1.0,
        "partitions": 30, "retention_hours": 168, "pods": 8, "max_pods": 24, "availability_slo": 99.5}},
    "billing": {"label": "Billing: invoices (clean)", "request": _BASE},
}
