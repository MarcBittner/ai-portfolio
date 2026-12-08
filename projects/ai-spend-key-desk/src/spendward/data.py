"""Synthetic company: people, gateway keys, 30 days of model usage, vendors, devices."""
from __future__ import annotations

from datetime import date, timedelta

TODAY = date(2026, 6, 30)
DAYS = 30

# USD per million tokens: input, cached input, output. Illustrative list prices, not a vendor's.
MODELS = {
    "frontier-large": {"in": 15.0, "cached": 1.5, "out": 75.0, "vendor": "Provider A"},
    "mid-tier": {"in": 3.0, "cached": 0.3, "out": 15.0, "vendor": "Provider A"},
    "small-fast": {"in": 0.8, "cached": 0.08, "out": 4.0, "vendor": "Provider A"},
    "open-weights": {"in": 0.5, "cached": 0.5, "out": 1.5, "vendor": "Provider B"},
}
BATCH_DISCOUNT = 0.5

PEOPLE = {
    "ana": {"type": "employee", "tz": "US", "role": "researcher", "manager": "omar"},
    "omar": {"type": "employee", "tz": "US", "role": "research lead", "manager": "lena"},
    "lena": {"type": "employee", "tz": "US", "role": "operations lead", "manager": "lena"},
    "sam": {"type": "employee", "tz": "US", "role": "security lead", "manager": "lena"},
    "priya": {"type": "contractor", "tz": "India", "role": "engineer", "manager": "omar"},
    "ravi": {"type": "expert", "tz": "India", "role": "domain expert", "manager": "ana"},
    "dev": {"type": "contractor", "tz": "US", "role": "engineer", "manager": "omar"},
}

PROJECTS = {
    "evals": {"owner": "omar", "budget": 40000, "models": ["frontier-large", "mid-tier", "small-fast", "open-weights"]},
    "simulation": {"owner": "omar", "budget": 60000, "models": ["frontier-large", "mid-tier", "small-fast", "open-weights"]},
    "expert-review": {"owner": "ana", "budget": 4000, "models": ["mid-tier", "small-fast"]},
    "internal-tools": {"owner": "lena", "budget": 1500, "models": ["small-fast", "open-weights"]},
}

# id, owner, project, monthly limit (None = uncapped), base daily M tokens (in, out), cached share, model, batchable
_KEYS = [
    ("gk-evals-nightly", "ana", "evals", 30000, 40.0, 5.0, 0.05, "frontier-large", True),
    ("gk-sim-rollouts", "priya", "simulation", 60000, 120.0, 9.0, 0.70, "mid-tier", False),
    ("gk-tagging", "dev", "internal-tools", None, 30.0, 1.0, 0.02, "frontier-large", True),
    ("gk-expert-ui", "ravi", "expert-review", 3000, 6.0, 0.6, 0.55, "mid-tier", False),
    ("gk-slack-helper", "lena", "internal-tools", 500, 1.5, 0.2, 0.60, "small-fast", False),
    ("gk-old-prototype", "dev", "simulation", None, 0.0, 0.0, 0.0, "mid-tier", False),
]

OFFBOARDED = {"dev": TODAY - timedelta(days=6)}


def keys() -> dict:
    out = {}
    for kid, owner, project, limit, _i, _o, _c, model, batch in _KEYS:
        out[kid] = {"id": kid, "owner": owner, "project": project, "monthly_limit": limit,
                    "models": [model] if kid != "gk-sim-rollouts" else ["mid-tier", "small-fast"],
                    "status": "active", "expires": None, "batchable": batch}
    return out


def usage() -> list[dict]:
    rows = []
    for kid, _owner, _project, _limit, mtok_in, mtok_out, cached, model, _batch in _KEYS:
        if not mtok_in:
            continue
        for n in range(DAYS):
            day = TODAY - timedelta(days=DAYS - 1 - n)
            f = 1 + ((n * 7 + len(kid)) % 5 - 2) * 0.04
            retry = 0
            if kid == "gk-sim-rollouts" and n >= DAYS - 3:
                f, retry = f * 3.4, 2100
            rows.append({"day": day.isoformat(), "key": kid, "model": model,
                         "in_mtok": round(mtok_in * f * (1 - cached), 3),
                         "cached_mtok": round(mtok_in * f * cached, 3),
                         "out_mtok": round(mtok_out * f, 3),
                         "rate_limited": retry})
    return rows


# name, kind, seats paid, seats active, USD/seat/month or monthly flat, renewal, notice days
VENDORS = [
    {"name": "Provider A (models)", "kind": "usage", "renewal": None, "notice": 0},
    {"name": "Chat suite", "kind": "seat", "paid": 120, "active": 83, "unit": 18.0, "renewal": "2026-07-24", "notice": 30},
    {"name": "Observability", "kind": "seat", "paid": 40, "active": 14, "unit": 31.0, "renewal": "2026-08-12", "notice": 30},
    {"name": "Design tool", "kind": "seat", "paid": 25, "active": 22, "unit": 45.0, "renewal": "2026-11-01", "notice": 60},
    {"name": "Password manager", "kind": "seat", "paid": 110, "active": 106, "unit": 8.0, "renewal": "2027-01-15", "notice": 30},
    {"name": "GPU cloud reservation", "kind": "flat", "monthly": 22000.0, "renewal": "2026-07-09", "notice": 14},
]

DEVICES = [
    {"owner": "ana", "device": "LT-101", "encrypted": True, "patched_days": 4, "edr": True},
    {"owner": "priya", "device": "LT-207", "encrypted": True, "patched_days": 41, "edr": True},
    {"owner": "dev", "device": "LT-188", "encrypted": True, "patched_days": 9, "edr": True},
    {"owner": "ravi", "device": "BYOD-9", "encrypted": False, "patched_days": 63, "edr": False},
]
PATCH_MAX_DAYS = 14

# Non-gateway access, per person.
ACCOUNTS = {
    "dev": ["Okta", "Google Workspace", "AWS IAM user", "Datadog", "GitHub", "GPU compute SSH key"],
    "priya": ["Okta", "Google Workspace", "AWS role", "GitHub", "GPU compute SSH key"],
    "ravi": ["Okta", "Expert review app"],
    "ana": ["Okta", "Google Workspace", "AWS role", "Datadog", "GitHub"],
}
# A key created straight at a provider never passes the company gateway, so limits do not apply.
DIRECT_KEYS = [{"owner": "dev", "vendor": "Provider B", "id": "pk-direct-77", "last_used_days": 1}]
