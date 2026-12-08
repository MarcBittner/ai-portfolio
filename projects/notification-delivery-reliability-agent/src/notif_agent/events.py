"""Deterministic synthetic delivery events, one dict per delivery attempt.

Each scenario is a 60-minute window: minutes 0-39 are the baseline, 40-59 the
incident window the alert fired on. A fault is injected into exactly one value of
one dimension (the stored ground truth), with confounders left random.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BASE_END = 2400
WINDOW_END = 3600
CHANNELS = ("email", "sms", "push", "in_app", "chat")
REGIONS = ("us-east", "us-west", "eu-west")
PG_SHARDS = tuple(f"shard-{i}" for i in range(1, 7))
PARTITIONS = tuple(f"p-{i}" for i in range(1, 9))
WORKFLOWS = {
    "email": ("password-reset", "invoice-paid", "weekly-digest"),
    "sms": ("login-code", "delivery-update"),
    "push": ("comment-mention", "price-drop", "new-follower"),
    "in_app": ("feed-item", "announcement"),
    "chat": ("deploy-notice", "alert-digest"),
}
PROVIDERS = {
    "email": ("mail-a", "mail-b"),
    "sms": ("sms-a", "sms-b"),
    "push": ("apns", "fcm"),
    "in_app": ("internal",),
    "chat": ("chat-api",),
}
GOOD_SHA, BAD_SHA = "a41c9e2", "c0ffee1"
GOOD_REV, BAD_REV = "tf-r41", "tf-r42"
TENANTS = 400


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    alert_channel: str
    alert_signal: str
    cause: str
    dimension: str | None
    value: str | None
    action: str | None
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("bad-deploy", "Email failures after a worker rollout",
             "The email failure rate tripped its SLO burn alert 10 minutes ago.",
             "email", "error_rate", "bad_deploy", "build_sha", BAD_SHA,
             "rollback", False),
    Scenario("provider-degradation", "SMS codes arriving late and failing",
             "SMS delivery errors are up and nothing was deployed.",
             "sms", "error_rate", "provider_degradation", "provider", "sms-b",
             "failover_provider", True),
    Scenario("postgres-saturation", "Email send latency climbing",
             "p95 time from trigger to provider hand-off on email is over its threshold.",
             "email", "p95", "db_saturation", "pg_shard", "shard-3",
             "rebalance_shard", False),
    Scenario("queue-backlog", "Push notifications arriving minutes late",
             "p95 delivery latency on push is rising while error rates look normal.",
             "push", "p95", "queue_backlog", "queue_partition", "p-5",
             "scale_consumers", False),
    Scenario("noisy-tenant", "Email 429s keep paging on-call",
             "The email failure rate paged on-call twice in an hour.",
             "email", "error_rate", "noisy_tenant", "tenant_id", "tenant-0042",
             "rate_limit_tenant", True),
    Scenario("terraform-drift", "Chat notices slow on some workers",
             "p95 on chat drifted up after an infrastructure change; the build did not change.",
             "chat", "p95", "infra_drift", "infra_rev", BAD_REV,
             "revert_terraform", False),
    Scenario("false-alarm", "p95 alert on in-app feed",
             "p95 on in_app crossed its threshold for a short stretch.",
             "in_app", "p95", "false_alarm", None, None, None, True),
)}


def _tenant(rng: random.Random) -> str:
    n = rng.randint(1, 20) if rng.random() < 0.3 else rng.randint(1, TENANTS)
    return f"tenant-{n:04d}"


def _base_event(rng: random.Random, ts: int, channel: str) -> dict:
    slow = rng.random() < 0.04
    dur = rng.lognormvariate(4.6, 0.35) * (3 if slow else 1)
    return {
        "ts": ts,
        "channel": channel,
        "workflow": rng.choice(WORKFLOWS[channel]),
        "status": 500 if rng.random() < 0.008 else 200,
        "duration_ms": round(dur, 1),
        "region": rng.choices(REGIONS, weights=(5, 3, 2))[0],
        "pg_shard": rng.choice(PG_SHARDS),
        "queue_partition": rng.choice(PARTITIONS),
        "build_sha": GOOD_SHA,
        "infra_rev": GOOD_REV,
        "tenant_id": _tenant(rng),
        "provider": rng.choice(PROVIDERS[channel]),
        "trace_id": f"{rng.getrandbits(48):012x}",
    }


def _fault(rng: random.Random, sc: Scenario, e: dict) -> None:
    s, ch = sc.id, e["channel"]
    if s == "bad-deploy" and ch == "email":
        if rng.random() < 0.4:
            e["build_sha"] = BAD_SHA
            if rng.random() < 0.42:
                e["status"] = 500
                e["duration_ms"] = round(e["duration_ms"] * 1.8, 1)
    elif s == "provider-degradation" and ch == "sms" and e["provider"] == "sms-b":
        e["duration_ms"] = round(rng.uniform(4800, 5200), 1)
        if rng.random() < 0.7:
            e["status"] = 504
    elif s == "postgres-saturation" and e["pg_shard"] == "shard-3" and ch in ("email", "push"):
        e["duration_ms"] = round(e["duration_ms"] * rng.uniform(5, 9), 1)
        if rng.random() < 0.06:
            e["status"] = 504
    elif s == "queue-backlog" and ch == "push" and e["queue_partition"] == "p-5":
        e["duration_ms"] = round(e["duration_ms"] * rng.uniform(6, 10), 1)
    elif s == "noisy-tenant" and ch == "email":
        if rng.random() < 0.18:
            e["tenant_id"] = "tenant-0042"
            e["status"] = 429 if rng.random() < 0.9 else 200
            e["duration_ms"] = round(rng.uniform(4, 12), 1)
    elif s == "terraform-drift" and ch == "chat":
        if rng.random() < 0.3:
            e["infra_rev"] = BAD_REV
            e["duration_ms"] = round(e["duration_ms"] * rng.uniform(4, 7), 1)
    elif (s == "false-alarm" and ch == "in_app"
          and e["ts"] > WINDOW_END - 90 and rng.random() < 0.5):
        e["duration_ms"] = round(e["duration_ms"] * 2.5, 1)


def generate(scenario_id: str, seed: int = 0) -> list[dict]:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    events: list[dict] = []
    for ts in range(0, WINDOW_END, 2):
        for _ in range(rng.choice((1, 1, 2))):
            e = _base_event(rng, ts, rng.choices(CHANNELS, weights=(5, 3, 5, 3, 3))[0])
            if ts >= BASE_END:
                _fault(rng, sc, e)
            events.append(e)
    return events
