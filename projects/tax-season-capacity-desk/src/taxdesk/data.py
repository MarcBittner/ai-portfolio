"""One invented AI tax-preparation platform on AWS, heading into filing season. Every figure is synthetic."""

from __future__ import annotations

SCENARIOS = {"steady": 4, "fast": 8, "surge": 14}

# elasticity: how fast this resource's load grows relative to product traffic growth
LIMITS = [
    {"id": "pg_iops", "name": "RDS Postgres primary write IOPS (return saves)", "unit": "IOPS", "current": 9200, "limit": 16000, "elasticity": 1.0,
     "remedy": "Partition return tables by tax firm and move review reads to replicas", "weeks": 14, "effort": 36, "skill": "database"},
    {"id": "pg_conns", "name": "Postgres connections behind RDS Proxy", "unit": "connections", "current": 1450, "limit": 2000, "elasticity": 0.7,
     "remedy": "Transaction pooling and per-service connection budgets before the deadline", "weeks": 5, "effort": 8, "skill": "database"},
    {"id": "nat_ports", "name": "NAT gateway source ports to the e-file transmitter", "unit": "ports", "current": 38000, "limit": 55000,
     "elasticity": 0.9, "remedy": "Add NAT addresses per AZ and keep-alive reuse in the e-file client", "weeks": 3, "effort": 5, "skill": "network"},
    {"id": "lb_conns", "name": "ALB to ECS Fargate task connections", "unit": "connections", "current": 61000, "limit": 100000,
     "elasticity": 0.8, "remedy": "Target-tracking autoscaling on request count, tuned deregistration delay on deploy", "weeks": 4, "effort": 10, "skill": "aws"},
    {"id": "ch_ingest", "name": "Document ingest queue (W-2, 1099, K-1 extraction)", "unit": "MB/s", "current": 310, "limit": 600, "elasticity": 1.2,
     "remedy": "Split the ingest queue by document type and batch the extraction workers", "weeks": 10, "effort": 24, "skill": "database"},
    {"id": "node_cpu", "name": "Fargate vCPU service quota (prep workers)", "unit": "cores", "current": 520, "limit": 900, "elasticity": 0.85,
     "remedy": "Raise the Fargate quota and pre-warm capacity a week before each deadline", "weeks": 2, "effort": 4, "skill": "aws"},
]

SPEND_SHARE_NOTE = "USD per month at the current traffic level"
VENDORS = [
    {"id": "aws", "name": "AWS", "spend": 410000, "elasticity": 0.8,
     "levers": [{"id": "aws_commit", "label": "Cover the off-season baseline with a Compute Savings Plan; leave the peak on demand", "pct": 0.09, "kind": "negotiate"},
                {"id": "aws_graviton", "label": "Move stateless Fargate services to Graviton", "pct": 0.06, "kind": "engineer"}]},
    {"id": "docai", "name": "Document extraction API", "spend": 62000, "elasticity": 1.1,
     "levers": [{"id": "ch_tier", "label": "Commit to a filing-season page volume for a lower per-page price", "pct": 0.14, "kind": "negotiate"},
                {"id": "ch_ttl", "label": "Skip re-extraction of unchanged prior-year documents", "pct": 0.11, "kind": "engineer"}]},
    {"id": "datadog", "name": "Datadog", "spend": 88000, "elasticity": 1.0,
     "levers": [{"id": "dd_sample", "label": "Sample debug and health-check logs before ingestion", "pct": 0.18, "kind": "engineer"},
                {"id": "dd_commit", "label": "Annual commit on host and log tiers", "pct": 0.12, "kind": "negotiate"}]},
    {"id": "llm", "name": "Model API (return review)", "spend": 24000, "elasticity": 1.3,
     "levers": [{"id": "bt_sample", "label": "Route low-risk line items to a smaller model", "pct": 0.2, "kind": "engineer"}]},
]
OTHER_COGS = 170000
REVENUE = 5_400_000
REVENUE_ELASTICITY = 0.7  # revenue per seat grows slower than usage-driven cost

INCIDENTS = [
    {"id": "INC-401", "service": "returns-api", "start": 1210, "minutes": 38, "impact": 1.0, "detected_by": "monitor", "mttd": 2, "support_lag": 6, "cause": "bad deploy of the deduction-review service"},
    {"id": "INC-402", "service": "returns-api", "start": 1225, "minutes": 20, "impact": 0.3, "detected_by": "monitor", "mttd": 3, "support_lag": 6, "cause": "retry storm after INC-401"},
    {"id": "INC-403", "service": "efile-transmit", "start": 5300, "minutes": 95, "impact": 0.4, "detected_by": "customer", "mttd": 41, "support_lag": 52, "cause": "acknowledgement poller stalled; rejects not surfaced"},
    {"id": "INC-404", "service": "document-ingest", "start": 9100, "minutes": 55, "impact": 0.6, "detected_by": "monitor", "mttd": 4, "support_lag": 12, "cause": "OCR worker pool hit the Fargate quota"},
    {"id": "INC-405", "service": "returns-api", "start": 14400, "minutes": 14, "impact": 1.0, "detected_by": "monitor", "mttd": 1, "support_lag": 5, "cause": "RDS Multi-AZ failover"},
    {"id": "INC-406", "service": "client-portal", "start": 20500, "minutes": 240, "impact": 0.5, "detected_by": "customer", "mttd": 130, "support_lag": 75, "cause": "client document uploads stuck behind a K-1 batch"},
    {"id": "INC-407", "service": "efile-transmit", "start": 26800, "minutes": 22, "impact": 1.0, "detected_by": "monitor", "mttd": 2, "support_lag": 9, "cause": "NAT port exhaustion to the e-file transmitter on deadline day"},
    {"id": "INC-408", "service": "document-ingest", "start": 31000, "minutes": 33, "impact": 0.25, "detected_by": "monitor", "mttd": 6, "support_lag": 14, "cause": "slow query from a new firm-level filter"},
    {"id": "INC-409", "service": "returns-api", "start": 36500, "minutes": 61, "impact": 0.5, "detected_by": "customer", "mttd": 28, "support_lag": 44, "cause": "connection pool exhausted in the March 15 business-return spike"},
    {"id": "INC-410", "service": "client-portal", "start": 41000, "minutes": 70, "impact": 0.35, "detected_by": "monitor", "mttd": 5, "support_lag": 11, "cause": "nightly backup overlapped with the upload peak"},
    {"id": "INC-411", "service": "efile-transmit", "start": 47200, "minutes": 18, "impact": 0.8, "detected_by": "monitor", "mttd": 2, "support_lag": 8, "cause": "tasks deregistered too fast during a deploy"},
    {"id": "INC-412", "service": "returns-api", "start": 53000, "minutes": 44, "impact": 0.7, "detected_by": "customer", "mttd": 19, "support_lag": 37, "cause": "cache stampede after a tax-table update"},
]
PERIOD_MINUTES = 90 * 24 * 60
SLO = {"returns-api": 99.95, "efile-transmit": 99.9, "document-ingest": 99.9, "client-portal": 99.5}

TEAM = {"engineers": 11, "focus": 0.6, "weeks": 26, "managers": 0, "span_limit": 8}
OTHER_WORK = [
    {"id": "devex", "title": "Delivery: CI time, preview environments and a Terraform service template", "effort": 30, "skill": "devex", "fixed": True},
    {"id": "oncall", "title": "On-call runbooks, restore drills and SOC 2 evidence collection", "effort": 18, "skill": "reliability", "fixed": True},
    {"id": "upgrade", "title": "RDS Postgres major-version upgrade and OS patching", "effort": 22, "skill": "aws", "fixed": True},
]
