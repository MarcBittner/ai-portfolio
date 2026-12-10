"""The ad decision service being watched, and the trace each request emits.

Cache hits come from replaying a real cache, campaign rules are really evaluated and auctions really run.
Milliseconds are a fixed cost per unit of work, so every visitor sees the same numbers. Traffic is synthetic.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

COUNTRIES = ("US", "CA", "GB", "DE", "FR", "AU", "BR", "MX", "JP", "IN")
DEVICES = ("roku", "firetv", "tizen", "webos", "appletv", "androidtv")
PARTNERS = ("dsp-a", "dsp-b", "dsp-c", "dsp-d", "dsp-e")
LINE_ITEMS_N = 40_000
DEVICES_N = 20_000
REQUESTS_PER_TRACE = 50
LOAD_RPS = 180_000
PODS = 60

MS_PARSE = 1.5
MS_CACHE_HIT = 0.8
MS_STORE_READ = 95.0
MS_PER_RULE = 0.004
MS_RENDER = 3.0
CFS_PERIOD_MS = 100.0


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    blurb: str
    cold_cache: bool = False
    indexed_rules: bool = True
    slow_partner: str = ""
    throttle_share: float = 0.0
    bad_minutes: int = 60
    host_note: str = "container_cpu_cfs_throttled_periods_total / periods: 0.4% (limit 1 core)"


SCENARIOS = {s.key: s for s in (
    Scenario("cold_cache", "A cache pod restarted during a node upgrade",
             "A node group was rolled an hour ago. The audience cache lost a replica and refilled from empty.", cold_cache=True),
    Scenario("slow_bidder", "One demand partner got slow",
             "Fill rate looks normal. Every ad request is slower, on every pod.", slow_partner="dsp-e"),
    Scenario("rule_scan", "A config push dropped the targeting index",
             "A campaign config change shipped. CPU is up on the ad decision pods and the cache is healthy.", indexed_rules=False),
    Scenario("cpu_throttle", "Slow with no slow span",
             "p99 doubled after a resources change. Every span in the trace looks fast.", throttle_share=0.4,
             host_note="container_cpu_cfs_throttled_periods_total / periods: 41% (limit 1 core, GOMAXPROCS=16)"),
    Scenario("short_blip", "A three-minute spike",
             "Throttled for three minutes during a traffic spike, until the autoscaler added pods.", throttle_share=0.4, bad_minutes=3,
             host_note="container_cpu_cfs_throttled_periods_total / periods: 39% for 3 min, then 0.5% after scale-out 60 → 84 pods"),
)}


@dataclass(frozen=True)
class LineItem:
    id: int
    country: str
    device: str
    priority: int
    cpm: float


@lru_cache(maxsize=1)
def line_items() -> tuple[LineItem, ...]:
    rng = random.Random(11)
    return tuple(LineItem(i, rng.choice(COUNTRIES), rng.choice(DEVICES), rng.randint(1, 12), round(rng.uniform(2, 30), 2))
                 for i in range(LINE_ITEMS_N))


@lru_cache(maxsize=1)
def targeting_index() -> dict[tuple[str, str], tuple[LineItem, ...]]:
    index: dict[tuple[str, str], list[LineItem]] = {}
    for li in line_items():
        index.setdefault((li.country, li.device), []).append(li)
    return {k: tuple(v) for k, v in index.items()}


def select(country: str, device: str, indexed: bool) -> tuple[LineItem | None, int]:
    """Returns the winning line item and how many line items were evaluated."""
    pool = targeting_index().get((country, device), ()) if indexed else line_items()
    matches = [li for li in pool if li.country == country and li.device == device]
    best = max(matches, key=lambda li: (li.priority, li.cpm, -li.id), default=None)
    return best, len(pool)


def segments(device_id: int) -> tuple[int, ...]:
    """What the segment store (and so the cache) holds for a device."""
    rng = random.Random(device_id)
    return tuple(sorted(rng.sample(range(500), 4)))


def device_stream(seed: str):
    rng = random.Random(seed)
    weights = [1 / (k + 1) ** 0.6 for k in range(DEVICES_N)]
    while True:
        yield from rng.choices(range(DEVICES_N), weights=weights, k=256)


@lru_cache(maxsize=16)
def cold_replay(n_requests: int) -> tuple[tuple[int, bool], ...]:
    """Replays traffic into a cache that starts empty. Returns (device, hit) per request."""
    seen: set[int] = set()
    out = []
    stream = device_stream("after-restart")
    for _ in range(n_requests):
        device = next(stream)
        out.append((device, device in seen))
        seen.add(device)
    return tuple(out)


def bids(rng: random.Random, sc: Scenario) -> list[dict]:
    out = []
    for p in PARTNERS:
        slow = p == sc.slow_partner
        out.append({"partner": p, "ms": rng.uniform(120, 240) if slow else rng.uniform(12, 38),
                    "cpm": round(rng.uniform(1, 9) if p == "dsp-e" else rng.uniform(2, 12), 2)})
    return out


def auction(bid_list: list[dict], floor: float, wait_ms: float) -> tuple[dict | None, float]:
    """Second-price auction over the bids that arrived within the wait. Returns the winner and the clearing price."""
    arrived = sorted((b for b in bid_list if b["ms"] <= wait_ms and b["cpm"] >= floor), key=lambda b: -b["cpm"])
    if not arrived:
        return None, 0.0
    price = arrived[1]["cpm"] if len(arrived) > 1 else floor
    return arrived[0], round(max(price, floor), 2)


BIDDER_WAIT_MS = 250.0


def request(sc: Scenario, seed: int = 0) -> dict:
    rng = random.Random(f"{sc.key}:{seed}")
    country, device_kind = rng.choice(COUNTRIES), rng.choice(DEVICES)
    spans: list[dict] = []

    def add(name: str, kind: str, ms: float, jitter: bool = True, **extra) -> None:
        spans.append({"id": f"s{len(spans) + 1}", "name": name, "kind": kind, "ms": round(ms * (rng.uniform(0.95, 1.05) if jitter else 1), 2), **extra})

    add("parse ad request + device", "app", MS_PARSE)
    if sc.cold_cache:
        device, hit = cold_replay((seed + 1) * REQUESTS_PER_TRACE)[-1]
    else:
        device, hit = rng.randrange(DEVICES_N), True
    add("audience cache: " + ("hit" if hit else "miss → segment store"), "cache", MS_CACHE_HIT if hit else MS_CACHE_HIT + MS_STORE_READ,
        device=device, hit=hit, segments=list(segments(device)))
    item, evaluated = select(country, device_kind, sc.indexed_rules)
    add("pick campaign (targeting rules)", "rules", 0.3 + evaluated * MS_PER_RULE, evaluated=evaluated, line_item=item.id if item else None)
    bid_list = bids(rng, sc)
    floor = item.cpm / 10 if item else 1.0
    winner, price = auction(bid_list, floor, BIDDER_WAIT_MS)
    add("bidder fan-out (wait for slowest)", "bidders", min(max(b["ms"] for b in bid_list), BIDDER_WAIT_MS), jitter=False,
        bids=bid_list, floor=round(floor, 2), winner=winner["partner"] if winner else None, price=price)
    add("render VAST response", "render", MS_RENDER)
    gap = CFS_PERIOD_MS * rng.uniform(0.9, 1.3) if rng.random() < sc.throttle_share else 0.0
    if gap:
        spans.insert(3, {"id": "gap", "name": "(not running: no span covers this)", "kind": "gap", "ms": round(gap, 2)})
    return {"trace_id": f"{sc.key}-{seed:02d}", "endpoint": "GET /v1/ad-decision", "country": country, "device": device_kind,
            "ms": round(sum(s["ms"] for s in spans), 1), "spans": spans}
