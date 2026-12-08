"""Deterministic synthetic pipeline telemetry, one dict per processed batch.

A batch is a slice of ad-platform, store or pixel data moving through four stages
(ingest, normalize, attribute, serve). Each scenario is a 60-minute window: minutes
0-39 are the baseline, 40-59 the window the alert fired on. A fault is injected into
exactly one value of one dimension (the stored ground truth); confounders stay random.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BASE_END = 2400
WINDOW_END = 3600
STAGES = ("ingest", "normalize", "attribute", "serve")
SOURCES = ("meta-ads", "google-ads", "tiktok-ads", "klaviyo", "shopify", "pixel")
REGIONS = ("us-central1", "us-east4", "us-west1")
POOLS = ("pool-ondemand-a", "pool-ondemand-b", "pool-spot-a", "pool-spot-b", "pool-batch")
POOL_COST = {"pool-ondemand-a": 1.0, "pool-ondemand-b": 1.0, "pool-spot-a": 0.4,
             "pool-spot-b": 0.4, "pool-batch": 0.7}
GOOD_BUILD, BAD_BUILD = "a41c9e2", "c0ffee1"
GOOD_SCHEMA, BAD_SCHEMA = "orders-v14", "orders-v15"
BRANDS = 400
NOISY_BRAND = "brand-0042"


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    alert_stage: str
    alert_signal: str
    cause: str
    dimension: str | None
    value: str | None
    action: str | None
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("bad-deploy", "Attribution runs failing after a release",
             "Failed-batch rate on the attribute stage tripped its alert 10 minutes after "
             "a model-job rollout.",
             "attribute", "error_rate", "bad_deploy", "build", BAD_BUILD,
             "rollback", False),
    Scenario("traffic-spike", "Flash-sale spike, ingest lag climbing",
             "p95 batch lag on ingest is over its threshold and still rising; a customer "
             "campaign went live early.",
             "ingest", "p95", "saturation", "node_pool", "pool-spot-b",
             "scale_pool", True),
    Scenario("provider-maintenance", "One ad platform stopped answering",
             "Ingest failures are up and nothing was deployed.",
             "ingest", "error_rate", "provider_maintenance", "source", "tiktok-ads",
             "backfill_after_window", True),
    Scenario("noisy-brand", "Ingest rejections keep paging",
             "Ingest rejects paged on-call twice in an hour.",
             "ingest", "error_rate", "noisy_tenant", "brand", NOISY_BRAND,
             "isolate_brand", False),
    Scenario("schema-drift", "Store orders failing to parse",
             "Normalize failures started with no deploy; dead-letter depth is growing.",
             "normalize", "error_rate", "schema_drift", "schema_version", BAD_SCHEMA,
             "schema_mapping", False),
    Scenario("false-alarm", "Serve latency alert blip",
             "p95 on the serve stage crossed its threshold for a short stretch.",
             "serve", "p95", "false_alarm", None, None, None, True),
)}


def _brand(rng: random.Random) -> str:
    n = rng.randint(1, 20) if rng.random() < 0.3 else rng.randint(1, BRANDS)
    return f"brand-{n:04d}"


def _cost(duration_ms: float, pool: str) -> float:
    return round(0.006 * (duration_ms / 100) ** 0.7 * POOL_COST[pool], 5)


def _base_event(rng: random.Random, ts: int, stage: str) -> dict:
    source = rng.choices(SOURCES, weights=(4, 4, 2, 2, 3, 3))[0]
    slow = rng.random() < 0.04
    dur = rng.lognormvariate(4.6, 0.35) * (3 if slow else 1)
    pool = rng.choice(POOLS)
    return {
        "ts": ts,
        "stage": stage,
        "source": source,
        "status": 500 if rng.random() < 0.008 else 200,
        "duration_ms": round(dur, 1),
        "region": rng.choices(REGIONS, weights=(5, 3, 2))[0],
        "node_pool": pool,
        "pod": f"{stage}-{rng.randint(1, 12)}",
        "build": GOOD_BUILD,
        "schema_version": GOOD_SCHEMA if source == "shopify" else "none",
        "brand": _brand(rng),
        "cost_usd": 0.0,
        "batch_id": f"{rng.getrandbits(48):012x}",
    }


def _fault(rng: random.Random, sc: Scenario, e: dict) -> None:
    s = sc.id
    if s == "bad-deploy" and e["stage"] == "attribute":
        if rng.random() < 0.4:
            e["build"] = BAD_BUILD
            if rng.random() < 0.42:
                e["status"] = 500
                e["duration_ms"] = round(e["duration_ms"] * 1.8, 1)
    elif s == "traffic-spike" and e["node_pool"] == "pool-spot-b" and e["stage"] in (
            "ingest", "normalize"):
        e["duration_ms"] = round(e["duration_ms"] * rng.uniform(5, 9), 1)
        if rng.random() < 0.06:
            e["status"] = 504
    elif s == "provider-maintenance" and e["stage"] == "ingest":
        if e["source"] == "tiktok-ads":
            e["duration_ms"] = round(rng.uniform(4800, 5200), 1)
            if rng.random() < 0.7:
                e["status"] = 504
    elif s == "noisy-brand" and e["stage"] == "ingest":
        if rng.random() < 0.18:
            e["brand"] = NOISY_BRAND
            e["status"] = 429 if rng.random() < 0.9 else 200
            e["duration_ms"] = round(rng.uniform(4, 12), 1)
    elif s == "schema-drift" and e["stage"] == "normalize" and e["source"] == "shopify":
        if rng.random() < 0.7:
            e["schema_version"] = BAD_SCHEMA
            if rng.random() < 0.85:
                e["status"] = 422
    elif (s == "false-alarm" and e["stage"] == "serve"
          and e["ts"] > WINDOW_END - 90 and rng.random() < 0.5):
        e["duration_ms"] = round(e["duration_ms"] * 2.5, 1)


def generate(scenario_id: str, seed: int = 0) -> list[dict]:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    events: list[dict] = []
    for ts in range(0, WINDOW_END, 2):
        for _ in range(rng.choice((1, 1, 2))):
            e = _base_event(rng, ts, rng.choices(STAGES, weights=(5, 5, 3, 3))[0])
            if ts >= BASE_END:
                _fault(rng, sc, e)
            e["cost_usd"] = _cost(e["duration_ms"], e["node_pool"])
            events.append(e)
    return events
