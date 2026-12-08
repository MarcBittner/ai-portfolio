"""A synthetic multi-cluster fleet. Every number is invented; the analyses in analysis.py read only this."""

from __future__ import annotations

LATEST = (1, 31)
WINDOW_MIN = 30 * 24 * 60
TARGET_UTIL = 0.65
COMMIT_TARGET = 0.70
COMMIT_DISCOUNT = 0.28
SPOT_DISCOUNT = 0.65
SPOT_SHIFT = 0.5
REALISATION = 0.8
CURRENT_COMMIT_USD = 60000

CLUSTERS: dict[str, dict] = {
    "stage-use1": {"region": "us-east-1", "env": "stage", "version": "1.31", "support_days_left": 400},
    "prod-use1-a": {"region": "us-east-1", "env": "prod", "version": "1.29", "support_days_left": 95},
    "prod-use1-b": {"region": "us-east-1", "env": "prod", "version": "1.28", "support_days_left": 20},
    "prod-usw2-a": {"region": "us-west-2", "env": "prod", "version": "1.30", "support_days_left": 260},
    "prod-euw1-a": {"region": "eu-west-1", "env": "prod", "version": "1.29", "support_days_left": 95},
    "dr-usw2": {"region": "us-west-2", "env": "dr", "version": "1.28", "support_days_left": 20},
}

# id: (cluster, tier, slo target %, measured availability % over 30d, cpu requested, cpu p95 used, USD/month,
#      on-demand share, can run on spot, identity mode, wildcard IAM, static key age in days)
_T = [
    ("vault-sync", "prod-use1-a", 1, 99.95, 99.972, 480, 210, 41000, 0.7, False, "irsa", False, 0),
    ("edge-gateway", "prod-use1-a", 1, 99.99, 99.981, 640, 380, 52000, 0.9, False, "irsa", False, 0),
    ("audit-pipeline", "prod-use1-a", 2, 99.9, 99.95, 300, 90, 19000, 0.8, True, "static_key", False, 212),
    ("sso-bridge", "prod-use1-b", 1, 99.95, 99.96, 220, 140, 17000, 0.8, False, "shared_role", False, 0),
    ("billing-sync", "prod-use1-b", 2, 99.9, 99.93, 260, 70, 15000, 0.85, True, "shared_role", False, 0),
    ("search-index", "prod-usw2-a", 2, 99.9, 99.89, 520, 160, 33000, 0.8, True, "irsa", False, 0),
    ("notif-worker", "prod-usw2-a", 3, None, None, 150, 30, 8000, 0.9, True, "static_key", False, 40),
    ("report-batch", "prod-usw2-a", 3, None, None, 380, 60, 14000, 1.0, True, "irsa", True, 0),
    ("session-store", "prod-euw1-a", 1, 99.95, 99.98, 360, 250, 30000, 0.6, False, "irsa", False, 0),
    ("api-compat", "prod-euw1-a", 2, 99.9, 99.97, 200, 120, 12000, 0.75, False, "irsa", True, 0),
    ("ci-runners", "stage-use1", 3, None, None, 600, 140, 22000, 1.0, True, "static_key", False, 400),
    ("replica-warm", "dr-usw2", 2, 99.9, 99.99, 280, 60, 16000, 0.9, False, "irsa", False, 0),
]
KEYS = ("cluster", "tier", "slo", "avail", "req", "p95", "usd", "od", "spot_ok", "identity", "wildcard", "key_age")
TENANTS: dict[str, dict] = {t[0]: dict(zip(KEYS, t[1:], strict=True)) for t in _T}
