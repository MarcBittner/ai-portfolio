"""One invented SaaS platform. Every figure is synthetic."""

from __future__ import annotations

SCENARIOS = {"steady": 4, "fast": 8, "surge": 14}

# elasticity: how fast this resource's load grows relative to product traffic growth
LIMITS = [
    {"id": "pg_iops", "name": "Postgres primary write IOPS", "unit": "IOPS", "current": 9200, "limit": 16000, "elasticity": 1.0,
     "remedy": "Shard the busiest tenant tables and move read traffic to replicas", "weeks": 14, "effort": 36, "skill": "database"},
    {"id": "pg_conns", "name": "Postgres connections behind the pooler", "unit": "connections", "current": 1450, "limit": 2000, "elasticity": 0.7,
     "remedy": "Transaction pooling and per-service connection budgets", "weeks": 5, "effort": 8, "skill": "database"},
    {"id": "nat_ports", "name": "NAT gateway source ports to the busiest external host", "unit": "ports", "current": 38000, "limit": 55000,
     "elasticity": 0.9, "remedy": "Add NAT addresses per AZ and keep-alive reuse in the HTTP clients", "weeks": 3, "effort": 5, "skill": "network"},
    {"id": "lb_conns", "name": "Load balancer to pod connections (ingress tier)", "unit": "connections", "current": 61000, "limit": 100000,
     "elasticity": 0.8, "remedy": "Scale ingress pods, tune connection draining and keep-alive timeouts on rollout", "weeks": 4, "effort": 10, "skill": "kubernetes"},
    {"id": "ch_ingest", "name": "ClickHouse analytics ingest", "unit": "MB/s", "current": 310, "limit": 600, "elasticity": 1.2,
     "remedy": "Re-shard the events table and batch inserts at the writer", "weeks": 10, "effort": 24, "skill": "database"},
    {"id": "node_cpu", "name": "Application node-group CPU", "unit": "cores", "current": 520, "limit": 900, "elasticity": 0.85,
     "remedy": "Raise the node-group ceiling and add a second instance family", "weeks": 2, "effort": 4, "skill": "kubernetes"},
]

SPEND_SHARE_NOTE = "USD per month at the current traffic level"
VENDORS = [
    {"id": "aws", "name": "AWS", "spend": 410000, "elasticity": 0.8,
     "levers": [{"id": "aws_commit", "label": "Raise savings-plan coverage from 55% to 75% of steady compute", "pct": 0.09, "kind": "negotiate"},
                {"id": "aws_graviton", "label": "Move stateless services to Graviton instances", "pct": 0.06, "kind": "engineer"}]},
    {"id": "clickhouse", "name": "ClickHouse", "spend": 62000, "elasticity": 1.1,
     "levers": [{"id": "ch_tier", "label": "Commit to a larger storage tier for a volume discount", "pct": 0.14, "kind": "negotiate"},
                {"id": "ch_ttl", "label": "Expire raw event rows after 90 days, keep rollups", "pct": 0.11, "kind": "engineer"}]},
    {"id": "datadog", "name": "Datadog", "spend": 88000, "elasticity": 1.0,
     "levers": [{"id": "dd_sample", "label": "Sample debug and health-check logs before ingestion", "pct": 0.18, "kind": "engineer"},
                {"id": "dd_commit", "label": "Annual commit on host and log tiers", "pct": 0.12, "kind": "negotiate"}]},
    {"id": "braintrust", "name": "Braintrust", "spend": 24000, "elasticity": 1.3,
     "levers": [{"id": "bt_sample", "label": "Log 20% of production traces instead of all", "pct": 0.2, "kind": "engineer"}]},
]
OTHER_COGS = 170000
REVENUE = 5_400_000
REVENUE_ELASTICITY = 0.7  # revenue per seat grows slower than usage-driven cost

INCIDENTS = [
    {"id": "INC-401", "service": "applications-api", "start": 1210, "minutes": 38, "impact": 1.0, "detected_by": "monitor", "mttd": 2, "support_lag": 6, "cause": "bad deploy of the scoring service"},
    {"id": "INC-402", "service": "applications-api", "start": 1225, "minutes": 20, "impact": 0.3, "detected_by": "monitor", "mttd": 3, "support_lag": 6, "cause": "retry storm after INC-401"},
    {"id": "INC-403", "service": "scheduling", "start": 5300, "minutes": 95, "impact": 0.4, "detected_by": "customer", "mttd": 41, "support_lag": 52, "cause": "calendar sync queue stalled"},
    {"id": "INC-404", "service": "search", "start": 9100, "minutes": 55, "impact": 0.6, "detected_by": "monitor", "mttd": 4, "support_lag": 12, "cause": "index shard rebalance saturated disks"},
    {"id": "INC-405", "service": "applications-api", "start": 14400, "minutes": 14, "impact": 1.0, "detected_by": "monitor", "mttd": 1, "support_lag": 5, "cause": "primary failover"},
    {"id": "INC-406", "service": "reporting", "start": 20500, "minutes": 240, "impact": 0.5, "detected_by": "customer", "mttd": 130, "support_lag": 75, "cause": "ClickHouse merge backlog slowed dashboards"},
    {"id": "INC-407", "service": "scheduling", "start": 26800, "minutes": 22, "impact": 1.0, "detected_by": "monitor", "mttd": 2, "support_lag": 9, "cause": "NAT port exhaustion to the calendar provider"},
    {"id": "INC-408", "service": "search", "start": 31000, "minutes": 33, "impact": 0.25, "detected_by": "monitor", "mttd": 6, "support_lag": 14, "cause": "slow query from a new filter"},
    {"id": "INC-409", "service": "applications-api", "start": 36500, "minutes": 61, "impact": 0.5, "detected_by": "customer", "mttd": 28, "support_lag": 44, "cause": "connection pool exhausted after a traffic spike"},
    {"id": "INC-410", "service": "reporting", "start": 41000, "minutes": 70, "impact": 0.35, "detected_by": "monitor", "mttd": 5, "support_lag": 11, "cause": "nightly export overlapped with ingest peak"},
    {"id": "INC-411", "service": "scheduling", "start": 47200, "minutes": 18, "impact": 0.8, "detected_by": "monitor", "mttd": 2, "support_lag": 8, "cause": "ingress pods drained too fast during a rollout"},
    {"id": "INC-412", "service": "applications-api", "start": 53000, "minutes": 44, "impact": 0.7, "detected_by": "customer", "mttd": 19, "support_lag": 37, "cause": "cache stampede after a flush"},
]
PERIOD_MINUTES = 90 * 24 * 60
SLO = {"applications-api": 99.95, "scheduling": 99.9, "search": 99.9, "reporting": 99.5}

TEAM = {"engineers": 11, "focus": 0.6, "weeks": 26, "managers": 0, "span_limit": 8}
OTHER_WORK = [
    {"id": "devex", "title": "Developer-experience: CI time and preview environments", "effort": 30, "skill": "devex", "fixed": True},
    {"id": "oncall", "title": "On-call tooling, uptime measurement and Support status page", "effort": 18, "skill": "reliability", "fixed": True},
    {"id": "upgrade", "title": "Kubernetes and Postgres version upgrades", "effort": 22, "skill": "kubernetes", "fixed": True},
]
