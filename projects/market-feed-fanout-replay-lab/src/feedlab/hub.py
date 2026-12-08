"""Fan-out hub. Every published tick gets the next sequence number and goes into a ring
buffer. Each subscriber has a bounded queue: when it is full the oldest message is
dropped and the subscriber is told the exact sequence range it missed, so it can ask for
a replay from the ring instead of losing data silently."""

from __future__ import annotations

import asyncio
import time
from collections import deque

RING = 5000
QUEUE = 64
LAT_SAMPLES = 4000


def pctl(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(p / 100 * len(s)))]


class Subscriber:
    def __init__(self, sid: str, symbols: set[str] | None, cap: int = QUEUE):
        self.id = sid
        self.symbols = symbols
        self.cap = cap
        self.q: asyncio.Queue = asyncio.Queue(maxsize=cap)
        self.dropped = 0
        self.gap: list[int] | None = None
        self.delivered = 0
        self.lat_us: deque[float] = deque(maxlen=LAT_SAMPLES)

    def wants(self, tick: dict) -> bool:
        return self.symbols is None or tick["sym"] in self.symbols

    def offer(self, tick: dict) -> None:
        if self.q.full():
            old = self.q.get_nowait()
            self.dropped += 1
            self.gap = [old["seq"], old["seq"]] if self.gap is None else [self.gap[0], old["seq"]]
        self.q.put_nowait(tick)

    def take_gap(self) -> list[int] | None:
        gap, self.gap = self.gap, None
        return gap


class Hub:
    def __init__(self, ring: int = RING):
        self.ring: deque[dict] = deque(maxlen=ring)
        self.seq = 0
        self.subs: dict[str, Subscriber] = {}
        self.lat_us: deque[float] = deque(maxlen=LAT_SAMPLES)
        self.published = 0

    def publish(self, tick: dict) -> dict:
        self.seq += 1
        msg = {**tick, "seq": self.seq, "pub_ns": time.perf_counter_ns()}
        self.ring.append(msg)
        self.published += 1
        for sub in self.subs.values():
            if sub.wants(msg):
                sub.offer(msg)
        return msg

    def subscribe(self, sid: str, symbols: set[str] | None, cap: int = QUEUE) -> Subscriber:
        sub = Subscriber(sid, symbols, cap)
        self.subs[sid] = sub
        return sub

    def unsubscribe(self, sid: str) -> None:
        self.subs.pop(sid, None)

    def replay(self, from_seq: int, to_seq: int | None = None,
               symbols: set[str] | None = None) -> dict:
        oldest = self.ring[0]["seq"] if self.ring else self.seq + 1
        items = [m for m in self.ring if m["seq"] >= from_seq
                 and (to_seq is None or m["seq"] <= to_seq)
                 and (symbols is None or m["sym"] in symbols)]
        return {"ticks": items, "oldest_available": oldest, "truncated": from_seq < oldest}

    def record_latency(self, sub: Subscriber, msg: dict) -> float:
        us = (time.perf_counter_ns() - msg["pub_ns"]) / 1000
        sub.lat_us.append(us)
        self.lat_us.append(us)
        sub.delivered += 1
        return us

    def stats(self) -> dict:
        lat = list(self.lat_us)
        return {"seq": self.seq, "subscribers": len(self.subs), "ring": len(self.ring),
                "p50_us": round(pctl(lat, 50)), "p99_us": round(pctl(lat, 99)),
                "max_us": round(max(lat)) if lat else 0,
                "dropped": sum(s.dropped for s in self.subs.values())}


def public(msg: dict, lat_us: float | None = None, replay: bool = False) -> dict:
    out = {k: v for k, v in msg.items() if k != "pub_ns"}
    out["type"] = "tick"
    if lat_us is not None:
        out["lat_us"] = round(lat_us)
    if replay:
        out["replay"] = True
    return out
