"""Seeded synthetic fleet: 24 sites, 5 regions, 7 days of hourly telemetry, three planned faults."""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass, field

SEED = 20261215
HOURS = 168
SLO_TARGET = 0.99
BUDGET = 1 - SLO_TARGET
LATENCY_SLO_MS = 2000

EU_REGIONS = frozenset({"eu-west-1", "eu-central-1"})

REGIONS = [
    ("us-east-1", "US-E", 7, "US"),
    ("us-west-2", "US-W", 6, "US"),
    ("eu-west-1", "EU", 2, "EU"),
    ("ap-southeast-2", "AP", 4, "APAC"),
    ("sa-east-1", "SA", 5, "LATAM"),
]

SITE_NAMES = [
    "Alder Yard", "Bramble Works", "Cinder Depot", "Dovetail Mill", "Ember Cold Store",
    "Fallow Quarry", "Gantry Hub", "Harrow Foundry", "Ironbark Dock", "Juniper Plant",
    "Kestrel Terminal", "Lantern Warehouse", "Marlow Works", "Nettle Yard", "Obsidian Depot",
    "Pylon Cold Store", "Quill Mill", "Rampart Dock", "Sable Hub", "Tamarack Plant",
    "Umber Terminal", "Vesper Warehouse", "Wicker Yard", "Yarrow Depot",
]

TYPES = {
    "edge-a": {"label": "Edge A (CPU, 4 cameras)", "cameras": 4, "events_per_hour": 450, "p95": 900},
    "edge-b": {"label": "Edge B (GPU, 8 cameras)", "cameras": 8, "events_per_hour": 800, "p95": 700},
}

RTSP_FLAP_SITE = "US-E-04"
RTSP_FLAP_HOURS = range(60, 72)
DISK_FILL_SITE = "AP-02"
DISK_FILL_HOURS = range(120, 141)


@dataclass
class Site:
    id: str
    name: str
    region: str
    residency: str
    type: str
    index: int
    hourly: list[dict] = field(default_factory=list, repr=False)

    @property
    def cameras(self) -> int:
        return TYPES[self.type]["cameras"]

    @property
    def mean_events(self) -> float:
        return statistics.fmean(h["events"] for h in self.hourly)


def _diurnal(hour: int) -> float:
    return 0.5 + 0.5 * math.sin(2 * math.pi * ((hour % 24) - 6) / 24)


def _hourly(site_id: str, stype: str) -> list[dict]:
    rng = random.Random(f"{SEED}:{site_id}")
    spec = TYPES[stype]
    rows = []
    for h in range(HOURS):
        d = _diurnal(h)
        events = int(spec["events_per_hour"] * (0.6 + 0.8 * d) * (1 + rng.uniform(-0.05, 0.05)))
        bad_ratio = 0.002 + rng.random() * 0.002
        streams = spec["cameras"]
        streams_up = streams - (1 if rng.random() < 0.01 else 0)
        disk = 38 + 6 * d + rng.uniform(-1, 1)
        upload_ok = 0.995 + rng.uniform(0, 0.004)
        if site_id == RTSP_FLAP_SITE and h in RTSP_FLAP_HOURS:
            streams_up = streams - (2 if h % 2 == 0 else 0)
            bad_ratio = 0.015 + rng.uniform(0, 0.004)
        if site_id == DISK_FILL_SITE and h in DISK_FILL_HOURS:
            disk = min(100.0, 60 + (h - DISK_FILL_HOURS.start) * 2.2)
            if disk >= 95:
                upload_ok = 0.35 + rng.uniform(0, 0.05)
        p95 = spec["p95"] * (1 + rng.uniform(-0.08, 0.08)) + 2000 * max(0.0, bad_ratio - 0.004)
        cpu = (45 if stype == "edge-a" else 30) + 25 * d + rng.uniform(-3, 3)
        gpu = 40 + 35 * d + rng.uniform(-4, 4) if stype == "edge-b" else None
        rows.append(
            {
                "hour": h,
                "events": events,
                "bad": round(events * bad_ratio),
                "p95_ms": round(p95),
                "streams_total": streams,
                "streams_up": streams_up,
                "cpu_pct": round(cpu, 1),
                "gpu_pct": None if gpu is None else round(gpu, 1),
                "disk_pct": round(disk, 1),
                "upload_ok": round(upload_ok, 4),
            }
        )
    return rows


def build_sites() -> list[Site]:
    sites: list[Site] = []
    idx = 0
    for region, prefix, count, residency in REGIONS:
        for n in range(1, count + 1):
            site_id = f"{prefix}-{n:02d}"
            stype = "edge-b" if idx % 3 == 1 else "edge-a"
            sites.append(
                Site(site_id, SITE_NAMES[idx], region, residency, stype, idx, _hourly(site_id, stype))
            )
            idx += 1
    return sites


SITES = build_sites()
SITE_BY_ID = {s.id: s for s in SITES}

FAULTS = [
    {
        "id": "rtsp-flaps",
        "site": RTSP_FLAP_SITE,
        "title": "RTSP stream flaps",
        "window": "day 3, 12 hours",
        "effect": "two cameras drop and reconnect every other hour; latency tail grows",
    },
    {
        "id": "disk-fill",
        "site": DISK_FILL_SITE,
        "title": "Edge disk fills",
        "window": "day 6, 21 hours",
        "effect": "clip buffer reaches 100%, uploads fail until the disk is cleared; retries raise cloud cost",
    },
    {
        "id": "bad-build",
        "site": None,
        "title": "Bad build v2.14",
        "window": "release day",
        "effect": "latency regresses on Edge B sites only; found by the staged rollout",
    },
]


def _window(site: Site, last: int) -> list[dict]:
    return site.hourly[-last:]


def site_summary(site: Site) -> dict:
    day = _window(site, 24)
    events = sum(h["events"] for h in day)
    bad = sum(h["bad"] for h in day)
    last = site.hourly[-1]
    ups = [h["upload_ok"] for h in day]
    gpus = [h["gpu_pct"] for h in day if h["gpu_pct"] is not None]
    p95s = sorted(h["p95_ms"] for h in day)
    faults = [f["title"] for f in FAULTS if f["site"] == site.id]
    return {
        "id": site.id,
        "name": site.name,
        "region": site.region,
        "type": site.type,
        "streams_up": last["streams_up"],
        "streams_total": last["streams_total"],
        "cpu_pct": round(statistics.fmean(h["cpu_pct"] for h in day), 1),
        "gpu_pct": round(statistics.fmean(gpus), 1) if gpus else None,
        "p95_ms": p95s[int(len(p95s) * 0.95) - 1],
        "good_ratio": round(1 - bad / events, 4),
        "upload_success": round(statistics.fmean(ups), 4),
        "disk_pct": last["disk_pct"],
        "faults": faults,
    }


def site_detail(site: Site) -> dict:
    return {
        **site_summary(site),
        "series": {
            "p95_ms": [h["p95_ms"] for h in site.hourly],
            "upload_ok": [h["upload_ok"] for h in site.hourly],
            "streams_up": [h["streams_up"] for h in site.hourly],
            "disk_pct": [h["disk_pct"] for h in site.hourly],
        },
    }


def region_slo() -> list[dict]:
    out = []
    for region, _prefix, _count, residency in REGIONS:
        members = [s for s in SITES if s.region == region]
        events = sum(h["events"] for s in members for h in s.hourly)
        bad = sum(h["bad"] for s in members for h in s.hourly)
        recent_events = sum(h["events"] for s in members for h in s.hourly[-6:])
        recent_bad = sum(h["bad"] for s in members for h in s.hourly[-6:])
        consumed = (bad / events) / BUDGET
        burn = (recent_bad / recent_events) / BUDGET
        out.append(
            {
                "region": region,
                "residency": residency,
                "sites": len(members),
                "good_ratio": round(1 - bad / events, 5),
                "budget_consumed_pct": round(consumed * 100, 1),
                "budget_remaining_pct": round(max(0.0, 1 - consumed) * 100, 1),
                "burn_rate": round(burn, 2),
                "status": "ok" if burn < 1 and consumed < 0.8 else "warn" if burn < 2 else "page",
            }
        )
    return out


def build_cost() -> dict:
    rng = random.Random(f"{SEED}:cost")
    regions = []
    for region, _p, count, _r in REGIONS:
        days = []
        for day in range(7):
            s3 = count * 3.1 * (1 + rng.uniform(-0.04, 0.04))
            fn = count * 1.4 * (1 + rng.uniform(-0.04, 0.04))
            cw = count * 2.2 * (1 + rng.uniform(-0.04, 0.04))
            xfer = count * 1.8 * (1 + rng.uniform(-0.04, 0.04))
            if region == "ap-southeast-2" and day == 5:
                cw *= 3.2
                xfer *= 2.4
            days.append(
                {
                    "day": day + 1,
                    "s3": round(s3, 2),
                    "lambda": round(fn, 2),
                    "cloudwatch": round(cw, 2),
                    "transfer": round(xfer, 2),
                    "total": round(s3 + fn + cw + xfer, 2),
                }
            )
        med = statistics.median(d["total"] for d in days)
        for d in days:
            d["anomaly"] = d["total"] > 1.5 * med
        regions.append({"region": region, "median_day": round(med, 2), "days": days})
    return {"currency": "USD (invented figures)", "rule": "day total > 1.5x the region's median day", "regions": regions}


COST = build_cost()
