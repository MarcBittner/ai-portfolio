"""Fleet simulation: a seeded discrete-event model of many conversations sharing a pool of model workers.

Component times are SIMULATED (log-normal draws), not measured; the runtime, queueing, budgets and cost arithmetic are real code.
The point is to see how p95 per channel moves with worker count and with a shed-to-fast-model policy.
"""

from __future__ import annotations

import heapq
import math
import random

from .data import CHANNELS, OUT_TOKENS, PRICE_IN, PRICE_OUT, VERSIONS

MIX = (("lane", 0.6), ("window", 0.1), ("app", 0.3))
STT_MS, TTS_MS = 120, 140
LLM_MEDIAN, LLM_SIGMA = 450, 0.45
FAST_MEDIAN = 160
TOOL_MEDIAN = 40
SHED_DEPTH = 6


def pct(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def simulate(workers: int = 8, shed: bool = False, version: str = "v1", conversations: int = 300, rate: float = 2.0, seed: int = 7) -> dict:
    rng = random.Random(seed)
    events: list[tuple[float, int, str, int]] = []
    seq = 0
    t = 0.0
    convs = []
    for i in range(conversations):
        t += rng.expovariate(rate)
        ch = rng.choices([c for c, _ in MIX], [w for _, w in MIX])[0]
        convs.append({"channel": ch, "turns": rng.randint(3, 6)})
        heapq.heappush(events, (t, seq, "arrive", i))
        seq += 1
    prompt = VERSIONS[version]["prompt_tokens"]
    free = workers
    queue: list[tuple[float, int, float]] = []
    lat: dict[str, list[float]] = {c: [] for c in CHANNELS}
    cost = [0.0] * conversations
    done_turns = [0] * conversations
    shed_turns = 0
    busy_ms = 0.0
    end = 0.0

    def start(now: float, conv: int, asked_at: float) -> None:
        nonlocal free, seq, shed_turns, busy_ms
        free -= 1
        fast = shed and len(queue) >= SHED_DEPTH
        shed_turns += fast
        llm_ms = rng.lognormvariate(math.log(FAST_MEDIAN if fast else LLM_MEDIAN), LLM_SIGMA)
        busy_ms += llm_ms
        heapq.heappush(events, (now + llm_ms / 1000, seq, "llm_done", conv))
        seq += 1
        starts[conv] = asked_at

    starts: dict[int, float] = {}
    while events:
        now, _, kind, conv = heapq.heappop(events)
        end = now
        ch = convs[conv]["channel"]
        if kind in ("arrive", "next"):
            pre = rng.gauss(STT_MS, 20) / 1000 if CHANNELS[ch]["voice"] else 0.0
            heapq.heappush(events, (now + pre, seq, "ready", conv))
            seq += 1
            starts[conv] = now
        elif kind == "ready":
            if free > 0:
                asked = starts[conv]
                start(now, conv, asked)
            else:
                heapq.heappush(queue, (starts[conv], conv, now))
        elif kind == "llm_done":
            free += 1
            post = rng.lognormvariate(math.log(TOOL_MEDIAN), 0.5) + (rng.gauss(TTS_MS, 20) if CHANNELS[ch]["voice"] else 0)
            total_ms = (now - starts[conv]) * 1000 + post
            lat[ch].append(total_ms)
            n = done_turns[conv]
            cost[conv] += (prompt + 25 * n) * PRICE_IN + OUT_TOKENS * PRICE_OUT
            done_turns[conv] += 1
            if done_turns[conv] < convs[conv]["turns"]:
                heapq.heappush(events, (now + post / 1000 + rng.expovariate(1 / 6), seq, "next", conv))
                seq += 1
            if queue:
                asked, qc, _ = heapq.heappop(queue)
                start(now, qc, asked)
    out = {}
    for ch, vals in lat.items():
        b = CHANNELS[ch]["budget_ms"]
        out[ch] = {"turns": len(vals), "p50": round(pct(vals, 0.5)), "p95": round(pct(vals, 0.95)), "p99": round(pct(vals, 0.99)),
                   "budget_ms": b, "over_budget_pct": round(100 * sum(v > b for v in vals) / len(vals), 1), "ok": pct(vals, 0.95) <= b}
    return {"workers": workers, "shed": shed, "version": version, "conversations": conversations, "channels": out,
            "cost_per_conversation": round(math.fsum(cost) / conversations, 5), "shed_turns": shed_turns,
            "worker_utilisation_pct": round(100 * busy_ms / 1000 / (workers * max(end, 1e-9)), 1), "seed": seed}
