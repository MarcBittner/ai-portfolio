WORKLOADS = [
    {"name": "Seller bid rate per minute (ranking feature)", "consumer": "ML", "stateful": True, "event_time": True, "latency_s": 10, "events_per_s": 5000, "state_gb": 20},
    {"name": "Audit log copy to object storage", "consumer": "Compliance", "stateful": False, "event_time": False, "latency_s": 300, "events_per_s": 2000, "state_gb": 0},
    {"name": "Daily gross merchandise value report", "consumer": "Finance", "stateful": True, "event_time": True, "latency_s": 86400, "events_per_s": 3000, "state_gb": 5},
    {"name": "Chat message flag lookup", "consumer": "Trust and safety", "stateful": False, "event_time": False, "latency_s": 2, "events_per_s": 800, "state_gb": 0},
    {"name": "Buyer session windows (30 minute gap)", "consumer": "Product", "stateful": True, "event_time": True, "latency_s": 30, "events_per_s": 8000, "state_gb": 60},
    {"name": "Low-volume seller payout counter", "consumer": "Payments", "stateful": True, "event_time": False, "latency_s": 5, "events_per_s": 40, "state_gb": 0},
]


def choose(w: dict) -> dict:
    if w["latency_s"] >= 900:
        pick, why, flip = "warehouse batch job", "nobody needs the answer inside 15 minutes, so a scheduled warehouse query is cheaper to run and to debug", "a sub-minute latency target"
    elif not w["stateful"]:
        pick, why, flip = "plain consumer service or Kafka Connect", "no state and no event-time windows: a stateless consumer scales by partitions with nothing to checkpoint", "a join against a large changing table"
    elif w["events_per_s"] < 500 and w["state_gb"] < 1:
        pick, why, flip = "consumer service with a small database", "stateful but tiny: a keyed table in a database is simpler than running a stream cluster", "growth past a few thousand events per second"
    elif w["event_time"] and w["state_gb"] >= 1:
        pick, why, flip = "Flink", "event-time windows over out-of-order data with state larger than one process needs watermarks and checkpointed state", "an answer that tolerates processing-time windows"
    else:
        pick, why, flip = "Kafka Streams or a consumer service", "stateful but processing-time only: state fits a library embedded in the service", "a need for event-time correctness"
    return {**w, "pick": pick, "why": why, "would_change_if": flip}


def table() -> list[dict]:
    return [choose(w) for w in WORKLOADS]
