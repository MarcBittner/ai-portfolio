"""Synthetic pull-request history for four invented T3 domain teams. Nothing here is EquipmentShare data."""

from __future__ import annotations

import random

from t3review import clock
from t3review.clock import WEEK

WEEKS = 6
STAGES = ("coding", "review_wait", "ci", "release_wait")
RELEASE_TRAIN = ((0, 16), (2, 16), (4, 16))

TEAMS = [
    {
        "id": "telematics-ingest", "name": "Telematics ingest", "stack": "Kafka and Kinesis consumers, Python, DynamoDB", "seed": 11, "count": 38,
        "blurb": "Consumers for gen-3 tracker pings. Integration tests run against a local Kafka that flakes, so most changes run CI twice.",
        "authors": (("Dara Okonkwo", "ET"), ("Pavel Lindqvist", "PT"), ("Mina Castellanos", "ET"), ("Tobias Reyes", "UK"), ("Ife Adeyemi", "PT"), ("Joss Harrow", "ET")),
        "reviewers": (("ET", 5), ("PT", 3), ("UK", 1)), "coding": (6, 22), "latency": (1.5, 5.5), "ci": (17, 36), "release": "continuous", "release_hours": (1, 5), "open_scale": 30,
        "titles": ("Kinesis shard rebalance for gen-3 trackers", "Dedupe ping replays after consumer restart", "DynamoDB hot partition on asset id", "Backpressure on the geofence topic", "Batch the odometer rollups", "Dead-letter queue for malformed pings",
                   "Lag alarm per consumer group", "Local Kafka fixture speedup", "Idle-hours aggregation window fix", "Schema registry bump for ping v4", "Retry budget for the fuel-level sink", "Trim the ingest log volume"),
    },
    {
        "id": "fleet-service", "name": "Fleet service and maintenance", "stack": "Python services, PostgreSQL, GraphQL", "seed": 23, "count": 33,
        "blurb": "Service intervals, work orders and parts. Review, CI and release each take about as long, so no stage stands out.",
        "authors": (("Renata Voss", "PT"), ("Kofi Brandt", "ET"), ("Lucia Ferreira", "ET"), ("Hamid Soto", "PT"), ("Nell Ashby", "UK"), ("Owen Takahashi", "ET")),
        "reviewers": (("ET", 3), ("PT", 3), ("UK", 1)), "coding": (7, 22), "latency": (3, 8), "ci": (4, 15), "release": "continuous", "release_hours": (3, 15), "same_zone": 0.85, "open_scale": 30,
        "titles": ("Service interval rules by engine hours", "Work order merge for duplicate alerts", "Parts reservation lock timeout", "Technician schedule export", "GraphQL pagination on open work orders", "Overdue-service digest email",
                   "Fix the interval rollover at 10000 hours", "Warranty flag on work orders", "Backfill the service history table", "Bulk close of stale work orders"),
    },
    {
        "id": "rental-marketplace", "name": "Rental marketplace", "stack": "React, TypeScript, Node.js, GraphQL", "seed": 37, "count": 40,
        "blurb": "Quote-to-rental flow. Reviews come back fast, then changes sit until the next scheduled release train.",
        "authors": (("Imani Whitfield", "PT"), ("Jonas Berg", "ET"), ("Priya Raman", "ET"), ("Cal Mercer", "PT"), ("Zadie Orlov", "UK")),
        "reviewers": (("ET", 3), ("PT", 3), ("UK", 1)), "coding": (6, 20), "latency": (1, 4), "ci": (3, 9), "release": "train", "same_zone": 0.8, "open_scale": 25,
        "titles": ("Quote totals with delivery fee", "Branch picker keyboard support", "Rental extension request flow", "Cart expiry banner", "GraphQL fragment cleanup for the catalog", "Availability calendar by branch",
                   "Damage waiver copy and consent", "Saved quotes list", "Sticky price summary on mobile", "Search filter for attachments"),
    },
    {
        "id": "driver-safety", "name": "In-cab driver safety", "stack": "Python, Kinesis, React Native", "seed": 53, "count": 29,
        "blurb": "Fatigue and harsh-event alerts. Half the authors are in the UK; most reviewers are in US Pacific, so changes wait for the other side of the world.",
        "authors": (("Edda Lowry", "UK"), ("Samir Qureshi", "UK"), ("Bree Fontaine", "PT"), ("Tomas Ibarra", "ET"), ("Keira Doyle", "UK"), ("Gethin Pryce", "UK"), ("Anil Mehra", "UK")),
        "reviewers": (("PT", 7), ("ET", 1)), "coding": (6, 20), "latency": (2.5, 6), "ci": (3, 8), "release": "continuous", "release_hours": (1, 5), "same_zone": 0.1, "open_scale": 55,
        "titles": ("Fatigue score smoothing window", "Harsh-braking threshold per vehicle class", "In-cab chime volume setting", "Seatbelt alert debounce", "Driver coaching summary screen", "Camera event upload retry",
                   "Quiet hours for non-urgent alerts", "Distraction alert false-positive fix", "Per-site alert routing", "Offline buffer for in-cab events"),
    },
]

COMMITMENTS = [
    {"id": "q1-gen3", "team": "telematics-ingest", "name": "Gen-3 tracker ingest cutover to Kinesis", "due": "end of Q1", "planned_pct": 70, "delivered_pct": 49},
    {"id": "q1-intervals", "team": "fleet-service", "name": "Service intervals by engine hours, all branches", "due": "end of Q1", "planned_pct": 65, "delivered_pct": 68},
    {"id": "q1-quotes", "team": "rental-marketplace", "name": "Self-serve quote-to-rental flow v2", "due": "end of Q1", "planned_pct": 60, "delivered_pct": 55},
    {"id": "q1-fatigue", "team": "driver-safety", "name": "Fatigue alert GA for the US fleet", "due": "end of Q1", "planned_pct": 75, "delivered_pct": 52},
    {"id": "q1-coaching", "team": "driver-safety", "name": "Driver coaching summary in the mobile app", "due": "end of Q1", "planned_pct": 50, "delivered_pct": 54},
]
SLACK_PCT = 10


def _pick(rng: random.Random, weighted) -> str:
    total = sum(w for _, w in weighted)
    x = rng.random() * total
    for z, w in weighted:
        x -= w
        if x < 0:
            return z
    return weighted[-1][0]


def timeline(pr: dict, team: dict, rota: str | None = None) -> dict:
    """Stage hours for one pull request. rota adds a reviewer on that zone's working hours; the earlier first review wins."""
    opened = pr["opened"]
    first = clock.add_working(opened, pr["latency"], pr["reviewer_zone"])
    if rota:
        first = min(first, clock.add_working(opened, pr["latency"], rota))
    same = clock.add_working(opened, pr["latency"], pr["author_zone"])
    merged = first + pr["ci"]
    if team["release"] == "train":
        released = clock.next_window(merged, RELEASE_TRAIN)
    else:
        released = merged + pr["release_hours"]
    return {
        "coding": pr["coding"], "review_wait": round(first - opened, 1), "ci": pr["ci"], "release_wait": round(released - merged, 1),
        "handoff_lost": round(max(0.0, (first - opened) - (same - opened)), 1), "first_review": first, "merged": merged, "released": released,
    }


def _draw(rng: random.Random, team: dict, i: int) -> dict:
    name, zone = team["authors"][rng.randrange(len(team["authors"]))]
    same = team.get("same_zone")
    reviewer_zone = zone if same is not None and rng.random() < same else _pick(rng, team["reviewers"])
    lo, hi = team["latency"]
    pr = {
        "id": 4100 + team["seed"] * 10 + i, "title": team["titles"][i % len(team["titles"])], "author": name, "author_zone": zone, "reviewer_zone": reviewer_zone,
        "coding": round(rng.uniform(*team["coding"]), 1), "latency": round(rng.uniform(lo, hi), 1), "ci": round(rng.uniform(*team["ci"]), 1),
        "release_hours": round(rng.uniform(*team["release_hours"]), 1) if team["release"] == "continuous" else 0,
    }
    return pr


def _history(team: dict) -> list[dict]:
    rng = random.Random(team["seed"])
    out = []
    for i in range(team["count"]):
        pr = _draw(rng, team, i)
        day = rng.randrange(0, 5 * 5 + 4)
        day = day // 5 * 7 + day % 5
        local = clock.START + rng.random() * (clock.END - clock.START - 3)
        pr["opened"] = round(day * 24 + local - clock.ZONES[pr["author_zone"]], 1)
        tl = timeline(pr, team)
        pr.update(tl)
        pr["week"] = min(WEEKS - 1, int(pr["released"] // WEEK))
        out.append(pr)
    out.sort(key=lambda p: p["opened"])
    for n, p in enumerate(out):
        p["id"] = 4100 + team["seed"] * 100 + n
    return out


def _open(team: dict) -> list[dict]:
    rng = random.Random(team["seed"] * 7)
    out = []
    for i in range(12):
        pr = _draw(rng, team, i + 3)
        age = round(min(rng.expovariate(1 / team["open_scale"]) + 3, 9 * 24), 1)
        pr["opened"] = round(clock.NOW - age, 1)
        pr["state"] = "waiting for first review" if rng.random() < 0.7 else "changes requested, waiting for re-review"
        pr["age_hours"] = age
        pr["reviewer_in_hours"] = clock.in_hours(clock.NOW, pr["reviewer_zone"])
        out.append(pr)
    out.sort(key=lambda p: -p["age_hours"])
    for n, p in enumerate(out):
        p["id"] = 4100 + team["seed"] * 100 + 60 + n
    return out


HISTORY = {t["id"]: _history(t) for t in TEAMS}
OPEN = {t["id"]: _open(t) for t in TEAMS}
BY_ID = {t["id"]: t for t in TEAMS}
