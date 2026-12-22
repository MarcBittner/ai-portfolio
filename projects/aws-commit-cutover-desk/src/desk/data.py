"""Invented sample estate. Months are numbered 1 to 36 across a three-year AWS commitment."""

NOW = 16
ORACLE_TERM_END = 24
ORACLE_RENEWAL = 640_000

YEARS = [
    {"year": 1, "first": 1, "commit": 3_100_000, "budget": 6_150_000},
    {"year": 2, "first": 13, "commit": 4_750_000, "budget": 6_450_000},
    {"year": 3, "first": 25, "commit": 5_500_000, "budget": 6_100_000},
]

BASE_AWS = 248_000
BASE_GROWTH = 0.006

GATES = {
    "reconcile": "Data reconciled",
    "perf": "Load test passed",
    "rollback": "Rollback rehearsed",
    "notice": "Clients notified",
}

CLIENTS = [
    {
        "id": "bank",
        "name": "Cardinal Bank rewards",
        "sector": "Financial services",
        "aws": 96_000,
        "txn_m": 41.0,
        "target": 99.95,
        "actual": 99.91,
        "p95": 240,
        "p95_target": 300,
    },
    {
        "id": "retail",
        "name": "Juniper Stores loyalty",
        "sector": "Retail",
        "aws": 118_000,
        "txn_m": 88.0,
        "target": 99.9,
        "actual": 99.96,
        "p95": 180,
        "p95_target": 350,
    },
    {
        "id": "air",
        "name": "Skylark Air miles",
        "sector": "Travel",
        "aws": 74_000,
        "txn_m": 29.0,
        "target": 99.9,
        "actual": 99.93,
        "p95": 310,
        "p95_target": 400,
    },
    {
        "id": "hotel",
        "name": "Harbor Hotels stays",
        "sector": "Travel",
        "aws": 41_000,
        "txn_m": 12.0,
        "target": 99.9,
        "actual": 99.94,
        "p95": 265,
        "p95_target": 400,
    },
]

# done_month is set for services already on AWS.
SERVICES = [
    {
        "id": "files",
        "name": "Partner file exchange",
        "from": "Oracle Cloud VMs",
        "to": "AWS Transfer Family + S3",
        "oracle": 14_000,
        "aws": 11_000,
        "planned": 8,
        "done_month": 8,
        "clients": ["retail", "air"],
        "gates": ["reconcile", "perf", "rollback", "notice"],
    },
    {
        "id": "api",
        "name": "Member API",
        "from": "Oracle WebLogic",
        "to": "Amazon ECS on Fargate",
        "oracle": 52_000,
        "aws": 41_000,
        "planned": 12,
        "done_month": 13,
        "clients": ["bank", "retail", "air", "hotel"],
        "gates": ["reconcile", "perf", "rollback", "notice"],
    },
    {
        "id": "feed",
        "name": "Analytics feed",
        "from": "Oracle GoldenGate",
        "to": "AWS DMS to S3 to Snowflake",
        "oracle": 23_000,
        "aws": 19_000,
        "planned": 17,
        "done_month": None,
        "clients": ["retail", "hotel"],
        "gates": ["reconcile", "perf", "rollback"],
    },
    {
        "id": "offers",
        "name": "Offer engine",
        "from": "Oracle Cloud VMs",
        "to": "Amazon EKS",
        "oracle": 38_000,
        "aws": 34_000,
        "planned": 18,
        "done_month": None,
        "clients": ["retail", "air"],
        "gates": ["perf"],
    },
    {
        "id": "batch",
        "name": "Nightly points accrual",
        "from": "Oracle PL/SQL jobs",
        "to": "EMR Serverless",
        "oracle": 29_000,
        "aws": 26_000,
        "planned": 20,
        "done_month": None,
        "clients": ["air", "hotel"],
        "gates": [],
    },
    {
        "id": "ledger",
        "name": "Points ledger database",
        "from": "Oracle Database RAC",
        "to": "Amazon Aurora PostgreSQL",
        "oracle": 97_000,
        "aws": 68_000,
        "planned": 22,
        "done_month": None,
        "clients": ["bank", "retail", "air", "hotel"],
        "gates": ["rollback"],
    },
]

SAVINGS = [
    {"id": "idle", "name": "Turn off idle non-production at night", "monthly": 14_000, "effort": "Low"},
    {"id": "graviton", "name": "Move stateless services to Graviton", "monthly": 21_000, "effort": "Medium"},
    {"id": "storage", "name": "Tier old snapshots and logs to cheaper S3 classes", "monthly": 9_000, "effort": "Low"},
    {"id": "rightsize", "name": "Right-size over-provisioned client databases", "monthly": 33_000, "effort": "Medium"},
]
