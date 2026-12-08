"""Fluid-flow simulation of a gateway: cache, route, rate limit, fall back, queue, shed.

Deterministic: same scenario and policy give the same numbers. Units are millions of tokens.
"""

from dataclasses import asdict, dataclass
from math import fsum

from .catalog import MODELS, VENDORS

MINUTES = 60
BASE_TPM_M = 99.0  # about 1 trillion tokens a week

# class: (tier, share of tokens, cacheable share exact, cacheable share prefix, SLO p95 ms,
#         max queue wait s, owning team)
CLASSES = {
    "interactive": ("fast", 0.45, 0.18, 0.34, 2500, 4, "search"),
    "grid": ("standard", 0.35, 0.10, 0.30, 15000, 120, "tables"),
    "agent": ("deep", 0.20, 0.03, 0.38, 45000, 60, "agents"),
}
PRIORITY = ("interactive", "agent", "grid")
SUCCESS_SLO = {"interactive": 99.0, "grid": 97.0, "agent": 97.0}


@dataclass(frozen=True)
class Scenario:
    surge: float = 1.0
    agent_share: float = 0.20
    outage_vendor: str = ""
    outage_minute: int = 20
    outage_minutes: int = 15


@dataclass(frozen=True)
class Policy:
    routing: str = "cheapest"  # cheapest | fastest | headroom
    fallback: bool = True
    cache: str = "exact"  # off | exact | prefix
    priority_queue: bool = False
    reserved_capacity: float = 1.0  # multiplier on vendor rate limits, 1.0 to 6.0
    downshift_agent: bool = False  # send agent overflow to the standard tier


def _shares(agent_share: float) -> dict[str, float]:
    rest = 1 - agent_share
    base = CLASSES["interactive"][1] + CLASSES["grid"][1]
    return {"interactive": CLASSES["interactive"][1] / base * rest,
            "grid": CLASSES["grid"][1] / base * rest, "agent": agent_share}


def _ramp(minute: int, surge: float) -> float:
    return 1 + (surge - 1) * min(1.0, minute / 15)


def _order(tier: str, routing: str):
    models = [m for m in MODELS if m.tier == tier]
    if routing == "fastest":
        return sorted(models, key=lambda m: (m.latency_ms, m.id))
    return sorted(models, key=lambda m: (m.price, m.id))


def _allocate(want: float, tier: str, policy: Policy, room: dict, down: str):
    """Place `want` M tokens on models; returns [(model, amount)] and what did not fit."""
    models = _order(tier, policy.routing)
    placed = []
    if policy.routing == "headroom":
        live = [m for m in models if m.vendor != down or not policy.fallback]
        total = fsum(room[m.id] for m in live)
        if total > 0:
            take = min(want, total)
            for m in live:
                amt = take * room[m.id] / total
                if m.vendor != down and amt > 0:
                    placed.append((m, amt))
                    room[m.id] -= amt
            return placed, want - fsum(a for _, a in placed)
        return placed, want
    # without fallback a request is pinned to the vendor the strategy ranks first
    if not policy.fallback:
        first = models[0].vendor
        models = [m for m in models if m.vendor == first]
    left = want
    for m in models:
        if left <= 1e-9:
            break
        if m.vendor == down:
            continue
        amt = min(left, room[m.id])
        if amt > 0:
            placed.append((m, amt))
            room[m.id] -= amt
            left -= amt
    return placed, left


def simulate(sc: Scenario, policy: Policy) -> dict:
    shares = _shares(sc.agent_share)
    queue = {c: [] for c in CLASSES}  # [minute_enqueued, amount]
    totals = {c: {"arrived": 0.0, "cached": 0.0, "served": 0.0, "shed": 0.0} for c in CLASSES}
    lat = {c: [] for c in CLASSES}  # (ms, amount)
    cost_team = {v[6]: 0.0 for v in CLASSES.values()}
    vendor_tokens = dict.fromkeys(VENDORS, 0.0)
    downshifted = 0.0
    timeline = []
    order = PRIORITY if policy.priority_queue else ("grid", "agent", "interactive")

    for minute in range(MINUTES):
        in_outage = sc.outage_vendor and sc.outage_minute <= minute < (
            sc.outage_minute + sc.outage_minutes)
        down = sc.outage_vendor if in_outage else ""
        room = {m.id: m.tpm_m * policy.reserved_capacity for m in MODELS}
        shed_now = 0.0
        for cls in order:
            tier, _, exact, prefix, _, wait_s, team = CLASSES[cls]
            arrive = BASE_TPM_M * _ramp(minute, sc.surge) * shares[cls]
            hit = {"off": 0.0, "exact": exact, "prefix": prefix}[policy.cache]
            cached = arrive * hit
            totals[cls]["arrived"] += arrive
            totals[cls]["cached"] += cached
            lat[cls].append((40.0, cached))
            queue[cls].append([minute, arrive - cached])

            remaining = []
            for born, amount in queue[cls]:
                placed, left = _allocate(amount, tier, policy, room, down)
                if left > 1e-9 and cls == "agent" and policy.downshift_agent:
                    extra, left = _allocate(left, "standard", policy, room, down)
                    downshifted += fsum(a for _, a in extra)
                    placed += extra
                waited_ms = (minute - born) * 60000
                for m, amt in placed:
                    load = 1 - room[m.id] / (m.tpm_m * policy.reserved_capacity)
                    ms = m.latency_ms * (1 + 1.5 * max(0.0, load - 0.7)) + waited_ms
                    lat[cls].append((ms, amt))
                    totals[cls]["served"] += amt
                    cost_team[team] += amt * m.price
                    vendor_tokens[m.vendor] += amt
                if left > 1e-9:
                    if (minute - born + 1) * 60 > wait_s:
                        totals[cls]["shed"] += left
                        shed_now += left
                    else:
                        remaining.append([born, left])
            queue[cls] = remaining
        depth = fsum(a for q in queue.values() for _, a in q)
        timeline.append({"minute": minute, "queue_m": round(depth, 1),
                         "shed_m": round(shed_now, 1), "outage": bool(down)})

    return _summarize(sc, policy, totals, lat, queue, cost_team, vendor_tokens, downshifted,
                      timeline)


def _p95(samples) -> float:
    total = fsum(a for _, a in samples)
    if total <= 0:
        return 0.0
    run = 0.0
    for ms, amt in sorted(samples):
        run += amt
        if run >= 0.95 * total:
            return ms
    return samples[-1][0]


def _summarize(sc, policy, totals, lat, queue, cost_team, vendor_tokens, downshifted, timeline):
    classes, breaches = {}, []
    for cls, t in totals.items():
        left = fsum(a for _, a in queue[cls])
        done = t["arrived"] - left
        ok = 100 * (done - t["shed"]) / done if done else 100.0
        p95 = _p95(lat[cls])
        slo = CLASSES[cls][4]
        classes[cls] = {"success_pct": round(ok, 1), "p95_ms": round(p95),
                        "slo_p95_ms": slo, "slo_success_pct": SUCCESS_SLO[cls],
                        "shed_m": round(t["shed"], 1)}
        if ok < SUCCESS_SLO[cls]:
            breaches.append(f"{cls} success {ok:.1f}% < {SUCCESS_SLO[cls]}%")
        if p95 > slo:
            breaches.append(f"{cls} p95 {p95:.0f} ms > {slo} ms")
    arrived = fsum(t["arrived"] for t in totals.values())
    cost = fsum(cost_team.values())
    sent = fsum(vendor_tokens.values()) or 1.0
    return {
        "scenario": asdict(sc), "policy": asdict(policy), "classes": classes,
        "breaches": breaches,
        "tokens_m": round(arrived),
        "cache_hit_pct": round(100 * fsum(t["cached"] for t in totals.values()) / arrived, 1),
        "shed_pct": round(100 * fsum(t["shed"] for t in totals.values()) / arrived, 2),
        "peak_queue_m": max(p["queue_m"] for p in timeline),
        "cost_usd": round(cost),
        # reserved headroom is billed whether or not it is used
        "reserved_usd": round((policy.reserved_capacity - 1) * 4000),
        "cost_by_team": {k: round(v) for k, v in cost_team.items()},
        "vendor_share_pct": {k: round(100 * v / sent, 1) for k, v in vendor_tokens.items()},
        "downshifted_m": round(downshifted, 1),
        "timeline": timeline,
    }


def unit_cost(result: dict) -> float:
    """Dollars per 1M tokens answered, reserved headroom included."""
    answered = result["tokens_m"] * (1 - result["shed_pct"] / 100)
    return (result["cost_usd"] + result["reserved_usd"]) / max(answered, 1)
