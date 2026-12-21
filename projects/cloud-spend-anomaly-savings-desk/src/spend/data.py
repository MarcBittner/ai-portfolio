"""Deterministic synthetic billing rows in FOCUS column names (BilledCost, ChargeCategory, ...)."""

from __future__ import annotations

import random
from datetime import date, timedelta

START = date(2026, 10, 15)
END = date(2026, 12, 18)
MONTH_DAYS = 31

REQUIRED = ("ChargePeriodStart", "SubAccountName", "ServiceName", "SkuId", "BilledCost", "ChargeCategory")

TEAMS = {
    "inference-platform": {"budget": 60000.0, "owner": "ana.kovacs"},
    "data-lake": {"budget": 41000.0, "owner": "dev.patel"},
    "ci-build": {"budget": 34000.0, "owner": "lee.ortiz"},
    "web-services": {"budget": 30000.0, "owner": "sam.cho"},
}

SKUS = [
    ("inference-platform", "Compute", "gpu-h100-hour", 1400.0),
    ("inference-platform", "Compute", "cpu-general-hour", 260.0),
    ("inference-platform", "Storage", "ssd-volume-gb-month", 140.0),
    ("data-lake", "Storage", "object-standard-gb-month", 520.0),
    ("data-lake", "Network", "internet-egress-gb", 210.0),
    ("data-lake", "Compute", "spark-node-hour", 480.0),
    ("ci-build", "Compute", "build-runner-hour", 600.0),
    ("ci-build", "Compute", "gpu-test-hour", 280.0),
    ("ci-build", "Storage", "artifact-gb-month", 70.0),
    ("web-services", "Compute", "cpu-general-hour", 420.0),
    ("web-services", "Database", "managed-postgres-hour", 330.0),
    ("web-services", "Network", "cdn-egress-gb", 90.0),
]

SPIKES = {
    ("inference-platform", "gpu-h100-hour"): (date(2026, 12, 16), 2.7),
    ("data-lake", "internet-egress-gb"): (date(2026, 12, 17), 4.5),
}


def generate() -> list[dict]:
    rng = random.Random(7)
    rows = []
    d = START
    while d <= END:
        weekend = d.weekday() >= 5
        for team, service, sku, base in SKUS:
            factor = (0.82 if weekend else 1.0) * (1 + rng.uniform(-0.05, 0.05))
            spike = SPIKES.get((team, sku))
            if spike and d >= spike[0]:
                factor *= spike[1]
            cost = round(base * factor, 2)
            rows.append({
                "ChargePeriodStart": d.isoformat(),
                "SubAccountName": team,
                "ServiceName": service,
                "SkuId": sku,
                "BilledCost": cost,
                "ChargeCategory": "Usage",
                "Tags": {"owner": TEAMS[team]["owner"]},
            })
        d += timedelta(days=1)
    return rows


def validate_row(row: dict) -> str | None:
    missing = [c for c in REQUIRED if c not in row or row[c] in (None, "")]
    if missing:
        return "missing column " + ", ".join(missing)
    if row["SubAccountName"] not in TEAMS:
        return "unknown SubAccountName " + str(row["SubAccountName"])
    try:
        cost = float(row["BilledCost"])
        day = date.fromisoformat(str(row["ChargePeriodStart"]))
    except (TypeError, ValueError):
        return "BilledCost or ChargePeriodStart is not valid"
    if cost < 0:
        return "negative BilledCost on a Usage row"
    if day > END + timedelta(days=1):
        return "ChargePeriodStart is in the future"
    return None
