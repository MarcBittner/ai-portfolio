"""Event-driven quote pipeline: ingest -> price -> adjust -> floor -> book, with per-stage timing."""
from __future__ import annotations

import math
import random
import time
from collections import deque

from .experiment import Experiment, arm
from .guardrails import MARGIN_FLOOR, Adjustment
from .model import CostModel, Quote, make_quote

TARGET_MARGIN = 1.10
STAGES = ("ingest", "price", "adjust", "floor", "book")
BUCKETS_US = (50, 100, 250, 500, 1000, 5000)


class Metrics:
    def __init__(self) -> None:
        self.counters: dict[str, int] = {}
        self.hist: dict[str, list[int]] = {s: [0] * (len(BUCKETS_US) + 1) for s in STAGES}
        self.sum_us: dict[str, float] = dict.fromkeys(STAGES, 0.0)
        self.events: deque[dict] = deque(maxlen=60)
        self.depth = 0

    def inc(self, name: str, by: int = 1) -> None:
        self.counters[name] = self.counters.get(name, 0) + by

    def observe(self, stage: str, us: float) -> None:
        self.sum_us[stage] += us
        i = next((k for k, b in enumerate(BUCKETS_US) if us <= b), len(BUCKETS_US))
        self.hist[stage][i] += 1

    def prometheus(self) -> str:
        out = ["# TYPE freight_events_total counter"]
        out += [f'freight_events_total{{outcome="{k}"}} {v}' for k, v in sorted(self.counters.items())]
        out.append("# TYPE freight_stage_seconds histogram")
        for s in STAGES:
            run = 0
            for b, c in zip(BUCKETS_US, self.hist[s], strict=False):
                run += c
                out.append(f'freight_stage_seconds_bucket{{stage="{s}",le="{b / 1e6}"}} {run}')
            run += self.hist[s][-1]
            out.append(f'freight_stage_seconds_bucket{{stage="{s}",le="+Inf"}} {run}')
            out.append(f'freight_stage_seconds_sum{{stage="{s}"}} {self.sum_us[s] / 1e6:.6f}')
            out.append(f'freight_stage_seconds_count{{stage="{s}"}} {run}')
        out.append(f"freight_queue_depth {self.depth}")
        return "\n".join(out) + "\n"

    def p95_us(self, stage: str) -> int:
        total = sum(self.hist[stage])
        if not total:
            return 0
        run, need = 0, math.ceil(total * 0.95)
        for b, c in zip(BUCKETS_US, self.hist[stage], strict=False):
            run += c
            if run >= need:
                return b
        return BUCKETS_US[-1]


def lane_of(q: Quote) -> str:
    return f"{q.origin} > {q.dest}"


def win_prob(price: float, market: float) -> float:
    return 1.0 / (1.0 + math.exp(14.0 * (price / market - 1.0)))


def base_sample(model: CostModel, seed: int = 11, n: int = 400) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        q = make_quote(rng, 100000 + i)
        out.append({"lane": lane_of(q), "peak": q.peak, "cost": q.cost, "base": model.predict(q) * TARGET_MARGIN})
    return out


def run_events(model: CostModel, adj: Adjustment, exp: Experiment, metrics: Metrics,
               n: int, seed: int) -> dict:
    rng = random.Random(seed)
    outcome_rng = random.Random(seed + 1)
    queue: deque[Quote] = deque()
    start = time.perf_counter()
    made = 0
    clamped = 0
    skipped = 0
    while made < n or queue:
        for _ in range(min(25, n - made)):
            q = make_quote(rng, exp.arms["control"].n + exp.arms["treatment"].n + made + 1)
            queue.append(q)
            made += 1
        metrics.depth = len(queue)
        while queue:
            q = queue.popleft()
            t0 = time.perf_counter()
            touched = (adj.lane is None or lane_of(q) == adj.lane) and (not adj.peak_only or q.peak)
            t1 = time.perf_counter()
            base = model.predict(q) * TARGET_MARGIN
            t2 = time.perf_counter()
            which = arm(adj.id, q.qid)
            price = base * (1 + adj.delta) if (which == "treatment" and touched) else base
            t3 = time.perf_counter()
            floor = q.cost / (1 - MARGIN_FLOOR)
            if price < floor:
                price = floor
                clamped += 1
                metrics.inc("clamped")
            t4 = time.perf_counter()
            won = outcome_rng.random() < win_prob(price, q.market)
            if touched:
                exp.add(which, won, price - q.cost)
            else:
                skipped += 1
            t5 = time.perf_counter()
            for s, a, b in zip(STAGES, (t0, t1, t2, t3, t4), (t1, t2, t3, t4, t5), strict=True):
                metrics.observe(s, (b - a) * 1e6)
            metrics.inc("won" if won else "lost")
            metrics.inc("processed")
            metrics.events.append({"qid": q.qid, "lane": lane_of(q), "arm": which if touched else "n/a",
                                   "price": round(price), "won": won})
        metrics.depth = 0
    elapsed = time.perf_counter() - start
    return {"events": n, "untouched": skipped, "clamped": clamped,
            "events_per_sec": round(n / elapsed) if elapsed else 0}
