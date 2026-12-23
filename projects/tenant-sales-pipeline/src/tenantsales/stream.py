"""Door counter events replayed in arrival order: duplicates dropped, late events set aside, then applied."""

import random

WATERMARK_MINUTES = 20


def door_events(malls: list[dict], business_date: str) -> list[dict]:
    rng = random.Random(f"doors:{business_date}")
    events = []
    for mall in malls:
        for minute in range(10 * 60, 22 * 60, 10):
            event = {
                "event_id": f"{mall['mall_id']}-{business_date}-{minute}",
                "mall_id": mall["mall_id"],
                "event_minute": minute,
                "arrived_minute": minute + rng.randint(1, 6),
                "visitors": rng.randint(60, 240),
            }
            if rng.random() < 0.02:
                event["arrived_minute"] = minute + rng.randint(35, 90)
            events.append(event)
            if rng.random() < 0.04:
                events.append({**event, "arrived_minute": event["arrived_minute"] + 1})
    return sorted(events, key=lambda e: (e["arrived_minute"], e["event_id"]))


def consume(events: list[dict]) -> tuple[list[dict], dict]:
    seen: set[str] = set()
    on_time, late = [], []
    newest = 0
    duplicates = 0
    for event in events:
        if event["event_id"] in seen:
            duplicates += 1
            continue
        seen.add(event["event_id"])
        (late if event["event_minute"] < newest - WATERMARK_MINUTES else on_time).append(event)
        newest = max(newest, event["event_minute"])
    stats = {
        "read": len(events),
        "duplicates": duplicates,
        "late": len(late),
        "counted": len(on_time) + len(late),
        "visitors": sum(e["visitors"] for e in on_time + late),
        "watermark_minutes": WATERMARK_MINUTES,
    }
    return on_time + late, stats
