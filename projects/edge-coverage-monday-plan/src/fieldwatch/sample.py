"""An invented fleet: 48 sites, one week of hourly agent lines, eight things that went wrong."""
from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta

START = datetime(2026, 11, 30, 8, tzinfo=UTC)
HOURS = 168
CUSTOMERS = {
    "Fernhill Foods": ("eu-west-1", 6), "Lindqvist Papier": ("eu-west-1", 5), "Carrow Freight": ("eu-west-1", 5),
    "Tamsin Steel": ("us-east-1", 6), "Blue Mesa Bottling": ("us-east-1", 5), "Ardent Tyres": ("us-east-1", 4),
    "Pinecrest Cold Storage": ("us-west-2", 5), "Marlow Timber": ("us-west-2", 4), "Kestrel Parcels": ("ap-southeast-2", 5),
    "Yarran Grain": ("ap-southeast-2", 3),
}
TEAM = [
    {"name": "Nora", "place": "EU", "skills": ["edge"], "days": 4},
    {"name": "Pavel", "place": "EU", "skills": ["cloud", "network"], "days": 5},
    {"name": "Dana", "place": "US", "skills": ["edge", "network"], "days": 5},
    {"name": "Sam", "place": "US", "skills": ["cloud"], "days": 3},
]
PLANNED = [
    {"name": "Evidence for Friday's security audit", "owner": "Pavel", "days": 3, "fixed": True},
    {"name": "Region failover for the event store", "owner": "Pavel", "days": 2, "fixed": False},
    {"name": "Split the Terraform state by region", "owner": "Sam", "days": 3, "fixed": False},
    {"name": "Staging fleet with production agents", "owner": "Dana", "days": 4, "fixed": False},
    {"name": "Cut the edge image build to 10 minutes", "owner": "Nora", "days": 3, "fixed": False},
]


def sample_log() -> str:
    rng = random.Random(41)
    sites = []
    for customer, (region, count) in CUSTOMERS.items():
        code = "".join(w[0] for w in customer.split()).lower()
        for n in range(1, count + 1):
            sites.append({"site": f"{code}-{n:02d}", "customer": customer, "region": region, "cams": rng.choice([8, 10, 12, 16, 20, 24, 32]),
                          "cert": rng.randint(60, 300), "gpu": rng.uniform(58, 70), "buffer_max": rng.choice([200, 400])})
    by_name = {s["site"]: s for s in sites}
    release = {"ff-02", "ff-05", "cf-01", "ts-03", "bmb-02", "at-04"}
    by_name["pcs-02"]["cams"] = 32
    out = []
    for h in range(HOURS):
        ts = START + timedelta(hours=h)
        local = {"eu": 0, "us-e": -5, "us-w": -8, "ap": 10}
        for s in sites:
            name = s["site"]
            if name == "mt-03" and h >= 121:  # Saturday morning: the box is gone
                continue
            shift = next(v for k, v in local.items() if s["region"].startswith(k))
            busy = 7 <= (ts.hour + shift) % 24 < 22
            line = {
                "ts": ts.isoformat().replace("+00:00", "Z"), "site": name, "customer": s["customer"], "region": s["region"], "agent": "4.11.2",
                "cams": s["cams"], "fps_want": 10, "fps_got": round(rng.uniform(9.3, 10), 1), "changed_pct": rng.randint(30, 85) if busy else rng.randint(2, 9),
                "events": rng.randint(0, 6) if busy else 0, "rejected": 0, "queued": 0, "buffer_gb": round(rng.uniform(0.5, 2), 1),
                "buffer_max_gb": s["buffer_max"], "clock_ms": rng.randint(-40, 40), "cert_days": s["cert"] - h // 24,
                "gpu_c": round(s["gpu"] + (6 if busy else 0) + rng.uniform(-2, 2)),
            }
            if name in release and h >= 78:  # Thursday afternoon
                line |= {"agent": "4.12.0", "fps_got": 0.0, "events": 0, "gpu_c": round(s["gpu"] - 14)}
            if name in ("lp-01", "lp-04") and h >= 104:  # Friday evening
                line |= {"changed_pct": 0, "events": 0}
            if name == "at-02" and h >= 20 and busy:
                line |= {"gpu_c": rng.randint(90, 95), "fps_got": round(rng.uniform(5.2, 6.4), 1)}
            if s["region"] == "ap-southeast-2" and name in ("kp-01", "kp-03", "yg-02") and h >= 139:
                line |= {"clock_ms": 7_200_000 + rng.randint(-50, 50), "rejected": line["events"]}
            if name == "ts-05" and h >= 60:
                line |= {"queued": (h - 59) * 40, "buffer_gb": round(1.5 + (h - 59) * 1.45, 1), "buffer_max_gb": 200}
            if s["region"] == "us-west-2":
                line["cert_days"] = 8 - h // 24
            out.append(json.dumps(line, separators=(",", ":")))
    return "\n".join(out) + "\n"
