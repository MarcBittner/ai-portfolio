"""Fictional pipelines of a membership platform for creators."""

from __future__ import annotations

ACTIONS = {
    "quarantine_events": "Send events that break the contract to a dead-letter topic and pin the producer to its last good release",
    "scale_consumers": "Add consumers, up to one per partition",
    "add_partitions": "Add partitions first, then consumers: every partition already has its own consumer",
    "compact_files": "Compact the small files in the lake table and schedule compaction after each load",
    "no_action": "Leave it alone",
}

MEMBERSHIP_EVENT = {
    "event_id": {"type": "string", "required": True},
    "creator_id": {"type": "string", "required": True},
    "fan_id": {"type": "string", "required": True},
    "amount_cents": {"type": "integer", "required": True},
    "tier": {"type": "string", "required": True, "values": ["free", "paid", "annual"]},
}


def _member(n: int, **over) -> dict:
    return {"event_id": f"m-{n}", "creator_id": f"c-{n % 7}", "fan_id": f"f-{n}",
            "amount_cents": 500 + 100 * (n % 5), "tier": "paid", **over}


def _renamed(n: int) -> dict:
    e = _member(n)
    e["amount"] = e.pop("amount_cents") / 100
    return e


PIPELINES = [
    {
        "id": "membership-events", "title": "Membership events", "kind": "stream",
        "route": "Kafka > stream job > lake table > earnings store",
        "money": True, "slo_lag_s": 120,
        "events_per_s": 900, "per_consumer_per_s": 200, "consumers": 6, "partitions": 12,
        "lag_events": 2400, "cost_day": 212, "cost_baseline": 205, "small_files": 140,
        "contract": MEMBERSHIP_EVENT,
        "readers": {"amount_cents": ["creator earnings page", "payout batch"],
                    "tier": ["experiment dashboards"], "fan_id": ["recommendation features"]},
        "sample": [_member(1), _member(2), _renamed(3), _renamed(4), _member(5)],
        "story": "A producer release renamed a money field.",
    },
    {
        "id": "chat-search-index", "title": "Chat messages to search", "kind": "stream",
        "route": "Kafka > stream job > search index",
        "money": False, "slo_lag_s": 60,
        "events_per_s": 4800, "per_consumer_per_s": 600, "consumers": 6, "partitions": 24,
        "lag_events": 1_440_000, "cost_day": 340, "cost_baseline": 322, "small_files": 0,
        "contract": {"message_id": {"type": "string", "required": True},
                     "community_id": {"type": "string", "required": True},
                     "body": {"type": "string", "required": True}},
        "readers": {"body": ["community chat search"]},
        "sample": [{"message_id": "x1", "community_id": "g2", "body": "new episode is up"}],
        "story": "A popular launch tripled chat traffic.",
    },
    {
        "id": "live-viewership", "title": "Live video viewership", "kind": "stream",
        "route": "Kinesis > stream job > OLAP store",
        "money": False, "slo_lag_s": 90,
        "events_per_s": 7200, "per_consumer_per_s": 500, "consumers": 12, "partitions": 12,
        "lag_events": 2_160_000, "cost_day": 515, "cost_baseline": 480, "small_files": 0,
        "contract": {"stream_id": {"type": "string", "required": True},
                     "watch_ms": {"type": "integer", "required": True}},
        "readers": {"watch_ms": ["live audience chart"]},
        "sample": [{"stream_id": "s9", "watch_ms": 15000}],
        "story": "Every partition has a consumer and they are still behind.",
    },
    {
        "id": "earnings-rollup", "title": "Creator earnings rollup", "kind": "batch",
        "route": "orchestrated batch > lake table > warehouse",
        "money": True, "slo_lag_s": 3600,
        "events_per_s": 120, "per_consumer_per_s": 100, "consumers": 4, "partitions": 8,
        "lag_events": 90_000, "cost_day": 1180, "cost_baseline": 410, "small_files": 48_000,
        "contract": {"creator_id": {"type": "string", "required": True},
                     "total_cents": {"type": "integer", "required": True}},
        "readers": {"total_cents": ["finance report"]},
        "sample": [{"creator_id": "c-1", "total_cents": 128400}],
        "story": "The job is on time but its bill nearly tripled.",
    },
    {
        "id": "post-features", "title": "Recommendation features", "kind": "batch",
        "route": "orchestrated batch > object storage > key-value store",
        "money": False, "slo_lag_s": 7200,
        "events_per_s": 60, "per_consumer_per_s": 100, "consumers": 2, "partitions": 4,
        "lag_events": 18_000, "cost_day": 96, "cost_baseline": 91, "small_files": 300,
        "contract": {"post_id": {"type": "string", "required": True},
                     "score": {"type": "number", "required": True}},
        "readers": {"score": ["home feed ranking"]},
        "sample": [{"post_id": "p1", "score": 0.82, "model_version": "v7"}],
        "story": "A producer added a new field. Nothing downstream breaks.",
    },
]

# Hand-labelled answers for the eval; kept apart from the engine so a rule change can fail it.
LABELS = {
    "membership-events": ("contract_broken", "page", "quarantine_events"),
    "chat-search-index": ("lagging", "ticket", "scale_consumers"),
    "live-viewership": ("lagging", "ticket", "add_partitions"),
    "earnings-rollup": ("cost_spike", "ticket", "compact_files"),
    "post-features": ("healthy", "none", "no_action"),
}
