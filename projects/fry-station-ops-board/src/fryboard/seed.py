"""One invented shift for five stores. Deterministic, so every reset shows the same day."""
from datetime import timedelta

from .messages import SHIFT_MINUTES, SHIFT_START, TARGET_SECONDS

STORES = {"harbor": "Harbor Street", "mill": "Mill Road", "airport": "Airport Plaza",
          "campus": "Campus Center", "ridge": "Ridge Avenue"}
# Demand by hour from 10:00: lunch peaks at 12:00, dinner builds from 16:00.
DEMAND = [10, 18, 30, 24, 14, 12, 20, 26]
FAULT_WINDOWS = {
    "harbor": [(214, 219, "BASKET_JAM")],
    "mill": [(128, 146, "VISION_BLOCKED"), (163, 184, "VISION_BLOCKED"), (401, 409, "VISION_BLOCKED")],
    "airport": [(160, 172, "BASKET_JAM")],
    "campus": [],
    "ridge": [(305, 317, "OIL_PROBE")],
}
# The airport store's gateway lost its uplink here and is still holding these messages.
OUTAGE_STORE, OUTAGE = "airport", range(125, 200)


def at(minute: int, second: int = 0) -> str:
    return (SHIFT_START + timedelta(minutes=minute, seconds=second)).isoformat()


def shift_messages(store: str) -> list[dict]:
    offset = list(STORES).index(store)
    down = {m for start, end, _ in FAULT_WINDOWS[store] for m in range(start, end)}
    out = [{"id": f"hb-{m}", "at": at(m), "kind": "heartbeat"} for m in range(SHIFT_MINUTES)]
    for n, (start, end, code) in enumerate(FAULT_WINDOWS[store]):
        out.append({"id": f"fault-{n}", "at": at(start), "kind": "fault", "code": code})
        out.append({"id": f"ok-{n}", "at": at(end), "kind": "recovered"})
    items = list(TARGET_SECONDS)
    for hour, demand in enumerate(DEMAND):
        for n in range(demand):
            minute = hour * 60 + n * 60 // demand
            if minute in down:
                continue
            item = items[(n + offset) % len(items)]
            late = (n * 7 + hour + offset * 3) % 17 == 0
            seconds = TARGET_SECONDS[item] + (45 if late else (n + offset) % 9 - 4)
            out.append({"id": f"basket-{hour}-{n}", "at": at(minute, 30), "kind": "basket",
                        "item": item, "cook_seconds": seconds})
    return out


def held(message: dict) -> bool:
    minute = (int(message["at"][11:13]) - SHIFT_START.hour) * 60 + int(message["at"][14:16])
    return minute in OUTAGE


def buffered_batch() -> list[dict]:
    """What the gateway sends when it reconnects: the held messages newest first, some resent, two unreadable."""
    messages = shift_messages(OUTAGE_STORE)
    late = [m for m in messages if held(m)][::-1]
    resent = [m for m in messages if not held(m)][:6]
    broken = [{"id": "bad-clock", "at": "1970-01-01T00:00:00", "kind": "heartbeat"},
              {"id": "bad-code", "at": at(150), "kind": "fault", "code": "E??"}]
    return late + resent + broken
