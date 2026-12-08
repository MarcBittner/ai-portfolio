"""Synthetic tenant mixes for an analytical query platform. Names are fictional."""

from __future__ import annotations

import random

BASE = [
    {"name": "retail-bi", "tier": "gold", "baseline_qps": 20, "qps": 20, "svc": 0.15},
    {"name": "finance-dash", "tier": "silver", "baseline_qps": 12, "qps": 12, "svc": 0.25},
    {"name": "embedded-app", "tier": "bronze", "baseline_qps": 8, "qps": 8, "svc": 0.30},
    {"name": "agent-sandbox", "tier": "bronze", "baseline_qps": 5, "qps": 5, "svc": 0.20},
]


def _mix(**over) -> list[dict]:
    out = []
    for t in BASE:
        o = over.get(t["name"], {})
        out.append({**t, **o})
    return out


SAMPLES = {
    "steady": {"title": "Quiet Tuesday", "blurb": "Normal load on a shared 16-worker pool. Nothing to fix; the planner should say so.",
               "workers": 16, "budget": 24, "tenants": _mix()},
    "agent-burst": {"title": "An AI agent fans out", "blurb": "The agent sandbox tenant starts firing 70 queries per second (14x its baseline). Everyone's queries queue behind it.",
                    "workers": 16, "budget": 20, "tenants": _mix(**{"agent-sandbox": {"qps": 70}})},
    "heavy-report": {"title": "Slow dashboards go viral", "blurb": "Embedded-app dashboards now take a full second each and traffic is up. The cheap gold queries wait behind them.",
                     "workers": 16, "budget": 24, "tenants": _mix(**{"embedded-app": {"qps": 9, "svc": 1.0}})},
    "growth": {"title": "Quarter-end growth", "blurb": "Every tenant is up more than 2x. Quotas alone do not fit; the plan needs more workers, within budget.",
               "workers": 16, "budget": 32, "tenants": _mix(**{"retail-bi": {"qps": 44, "baseline_qps": 44}, "finance-dash": {"qps": 26, "baseline_qps": 26},
                                                              "embedded-app": {"qps": 17, "baseline_qps": 17}, "agent-sandbox": {"qps": 11, "baseline_qps": 11}})},
    "region-loss": {"title": "Region failover: half the capacity", "blurb": "Failover left 8 workers and a hard budget of 12. Not everyone can be served: see who is protected and who is shed.",
                    "workers": 8, "budget": 12, "tenants": _mix(**{"agent-sandbox": {"qps": 30}})},
    "impossible": {"title": "Gold tenant alone exceeds the budget", "blurb": "A gold tenant at 110 queries per second needs more workers than the budget allows. The plan cannot meet it and says so.",
                   "workers": 16, "budget": 24, "tenants": [{"name": "retail-bi", "tier": "gold", "baseline_qps": 60, "qps": 110, "svc": 0.40},
                                                           {"name": "finance-dash", "tier": "silver", "baseline_qps": 12, "qps": 12, "svc": 0.25}]},
}
KINDS = tuple(SAMPLES)


def generate(kind: str) -> dict:
    s = SAMPLES[kind]
    return {"workers": s["workers"], "budget": s["budget"], "tenants": [dict(t) for t in s["tenants"]]}


def eval_scenario(rng: random.Random) -> dict:
    n = rng.randint(3, 5)
    tiers = ["gold", "silver", "bronze", "bronze", "silver"]
    tenants = []
    for i in range(n):
        base = rng.choice([3, 5, 8, 12, 18])
        burst = rng.choice([1.0, 1.0, 1.0, 1.6, 4.0, 10.0]) if i == n - 1 or rng.random() < 0.25 else 1.0
        tenants.append({"name": f"t{i}", "tier": tiers[i], "baseline_qps": base, "qps": base * burst, "svc": rng.choice([0.1, 0.15, 0.2, 0.3, 0.6])})
    budget = rng.choice([16, 24, 32])
    return {"workers": rng.choice([8, 12, 16]), "budget": budget, "tenants": tenants}


def validate(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("scenario must be an object")
    try:
        workers, budget = int(raw["workers"]), int(raw["budget"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("workers and budget must be whole numbers") from exc
    if not 1 <= workers <= budget <= 200:
        raise ValueError("need 1 <= workers <= budget <= 200")
    ts = raw.get("tenants")
    if not isinstance(ts, list) or not 1 <= len(ts) <= 8:
        raise ValueError("between 1 and 8 tenants")
    out, seen = [], set()
    for t in ts:
        try:
            name, tier = str(t["name"])[:30], t["tier"]
            qps, base, svc = float(t["qps"]), float(t.get("baseline_qps", t["qps"])), float(t["svc"])
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError("each tenant needs name, tier, qps, svc (seconds)") from exc
        if tier not in ("gold", "silver", "bronze") or name in seen or not name:
            raise ValueError(f"bad tier or duplicate name: {name!r}")
        if not (0 <= qps <= 1000 and 0 < base <= 1000 and 0.01 <= svc <= 30):
            raise ValueError(f"{name}: qps 0-1000, baseline above 0, svc 0.01-30 s")
        seen.add(name)
        out.append({"name": name, "tier": tier, "baseline_qps": base, "qps": qps, "svc": svc})
    return {"workers": workers, "budget": budget, "tenants": out}
