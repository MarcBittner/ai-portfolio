"""Discrete-event simulation of one LLM layer under load: concurrency limit, queue, latency budget, failover,
structured-output validation and declared degradation modes."""
import heapq
import json

from .models import TIERS, rng_for

SCENARIOS = {
    "steady": {"label": "Steady load", "rate": 4.0, "n": 400, "concurrency": 12, "outage": None, "degrade": True},
    "spike": {"label": "Morning spike, no degradation modes", "rate": 14.0, "n": 400, "concurrency": 12, "outage": None, "degrade": False},
    "spike-degraded": {"label": "Morning spike, degradation modes on", "rate": 14.0, "n": 400, "concurrency": 12, "outage": None, "degrade": True},
    "provider-down": {"label": "Frontier provider down mid-run", "rate": 6.0, "n": 400, "concurrency": 12, "outage": "frontier", "degrade": True},
}
BUDGET_MS = 8000
QUEUE_SHED_MS = 20000
CHAIN = ["frontier", "small", "selfhosted"]
SCHEMA_KEYS = {"answer", "sources", "confidence"}


def _call_ms(tier: str, r) -> int:
    return int(TIERS[tier].median_ms * r.lognormvariate(0, 0.45))


def _model_reply(tier: str, r) -> str:
    if r.random() < TIERS[tier].malformed:
        return '{"answer": "see filing", "sources": [' 
    return json.dumps({"answer": "ok", "sources": ["10-K p.41"], "confidence": 0.8})


def valid(reply: str) -> bool:
    try:
        obj = json.loads(reply)
    except ValueError:
        return False
    return isinstance(obj, dict) and SCHEMA_KEYS <= obj.keys() and isinstance(obj["sources"], list)


def simulate(name: str) -> dict:
    sc = SCENARIOS[name]
    r = rng_for("reliability", name)
    t, slots = 0.0, [0.0] * sc["concurrency"]
    heapq.heapify(slots)
    done, modes = [], {"served": 0, "failover": 0, "repaired": 0, "degraded-cache": 0, "degraded-small-only": 0, "shed": 0, "late": 0}
    outage_from = sc["n"] * 0.35
    for i in range(sc["n"]):
        t += r.expovariate(sc["rate"]) * 1000
        free = heapq.heappop(slots)
        start = max(t, free)
        wait = start - t
        down = sc["outage"] and i >= outage_from
        if wait > QUEUE_SHED_MS and sc["degrade"]:
            modes["shed"] += 1
            heapq.heappush(slots, free)
            done.append(0)
            continue
        chain = CHAIN
        if sc["degrade"] and wait > BUDGET_MS * 0.25:
            chain = ["small", "selfhosted"]
            modes["degraded-small-only"] += 1
        if sc["degrade"] and wait > BUDGET_MS * 0.7:
            modes["degraded-cache"] += 1
            heapq.heappush(slots, start + 15)
            done.append(wait + 15)
            continue
        spent, failed_over, repaired = 0.0, False, False
        for tier in chain:
            if down and tier == "frontier":
                spent += 1500
                failed_over = True
                continue
            spent += _call_ms(tier, r)
            reply = _model_reply(tier, r)
            if not valid(reply):
                spent += _call_ms(tier, r) * 0.6
                reply = _model_reply(tier, r)
                repaired = True
                if not valid(reply):
                    failed_over = True
                    continue
            break
        modes["failover"] += failed_over
        modes["repaired"] += repaired
        modes["served"] += 1
        heapq.heappush(slots, start + spent)
        total = wait + spent
        modes["late"] += total > BUDGET_MS
        done.append(total)
    ok = sorted(x for x in done if x > 0)
    q = lambda p: round(ok[min(len(ok) - 1, int(len(ok) * p))])  # noqa: E731
    return {
        "scenario": name, "label": sc["label"], "requests": sc["n"], "budget_ms": BUDGET_MS,
        "p50_ms": q(0.5), "p95_ms": q(0.95), "p99_ms": q(0.99),
        "within_budget_pct": round(100 * sum(1 for x in ok if x <= BUDGET_MS) / sc["n"], 1),
        "modes": modes,
        "verdict": "meets the 8 s budget for 95% of requests" if sum(1 for x in ok if x <= BUDGET_MS) / sc["n"] >= 0.95 else "misses the budget",
    }
