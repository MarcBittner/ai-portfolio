from __future__ import annotations

import math

from pydantic import BaseModel, Field, field_validator

CRITERIA_NOW = ("speed", "cost")
CRITERIA_LATER = ("scale", "reliability", "evolvability")
CRITERIA = (*CRITERIA_NOW, *CRITERIA_LATER)

SCENARIOS: dict[str, dict] = {
    "model-integration": {
        "title": "How should product code reach language models?",
        "context": "Three teams call two vendors directly. Prompts, keys and retries live in each service.",
        "options": [
            {"name": "Call vendor SDKs directly", "scores": {"speed": 5, "cost": 4, "scale": 2, "reliability": 2, "evolvability": 1}, "reversibility": 2},
            {"name": "Internal gateway with routing and fallbacks", "scores": {"speed": 3, "cost": 3, "scale": 4, "reliability": 5, "evolvability": 5}, "reversibility": 4},
            {"name": "Self-host open models only", "scores": {"speed": 1, "cost": 2, "scale": 3, "reliability": 3, "evolvability": 3}, "reversibility": 2},
        ],
    },
    "data-pipeline": {
        "title": "How do documents reach the retrieval index?",
        "context": "Index is rebuilt nightly by a script. Freshness complaints are rising; corpus doubles every quarter.",
        "options": [
            {"name": "Keep the nightly batch rebuild", "scores": {"speed": 5, "cost": 5, "scale": 2, "reliability": 3, "evolvability": 2}, "reversibility": 5},
            {"name": "Incremental updates from a change log", "scores": {"speed": 3, "cost": 4, "scale": 4, "reliability": 4, "evolvability": 4}, "reversibility": 4},
            {"name": "Full streaming platform", "scores": {"speed": 1, "cost": 2, "scale": 5, "reliability": 4, "evolvability": 4}, "reversibility": 2},
        ],
    },
    "inference-serving": {
        "title": "Where does inference run for the next year?",
        "context": "Traffic is spiky and one region. Two enterprise customers ask for a second region.",
        "options": [
            {"name": "Managed API only", "scores": {"speed": 5, "cost": 3, "scale": 4, "reliability": 3, "evolvability": 2}, "reversibility": 3},
            {"name": "Managed API plus a self-hosted lane for steady load", "scores": {"speed": 2, "cost": 4, "scale": 4, "reliability": 5, "evolvability": 4}, "reversibility": 4},
            {"name": "All self-hosted GPU fleet", "scores": {"speed": 1, "cost": 2, "scale": 3, "reliability": 3, "evolvability": 3}, "reversibility": 1},
        ],
    },
    "build-vs-buy-ml": {
        "title": "Build, buy or adopt open source for the ML platform?",
        "context": "Five product teams each ship models differently. No shared registry, evaluation or rollback. A regulated customer base needs audit trails.",
        "options": [
            {"name": "Buy a managed ML platform", "scores": {"speed": 5, "cost": 3, "scale": 4, "reliability": 4, "evolvability": 2}, "reversibility": 2},
            {"name": "Adopt open-source registry and serving, run it ourselves", "scores": {"speed": 3, "cost": 4, "scale": 4, "reliability": 3, "evolvability": 5}, "reversibility": 4},
            {"name": "Build a custom platform in house", "scores": {"speed": 1, "cost": 1, "scale": 3, "reliability": 3, "evolvability": 4}, "reversibility": 1},
        ],
    },
    "shared-identity": {
        "title": "How do product lines share identity and access?",
        "context": "Each product line has its own login and role model. Customers with several products sign in separately and audits cover each system alone.",
        "options": [
            {"name": "Leave each product line alone", "scores": {"speed": 5, "cost": 5, "scale": 1, "reliability": 2, "evolvability": 1}, "reversibility": 5},
            {"name": "Shared identity provider, product lines migrate on their own schedule", "scores": {"speed": 3, "cost": 3, "scale": 5, "reliability": 4, "evolvability": 5}, "reversibility": 4},
            {"name": "One platform rewrite of all auth at once", "scores": {"speed": 1, "cost": 2, "scale": 5, "reliability": 3, "evolvability": 4}, "reversibility": 1},
        ],
    },
}


class Option(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    scores: dict[str, int]
    reversibility: int = Field(ge=1, le=5)

    @field_validator("scores")
    @classmethod
    def _scores(cls, v: dict[str, int]) -> dict[str, int]:
        for c in CRITERIA:
            if c not in v:
                raise ValueError(f"missing score: {c}")
            if not 1 <= v[c] <= 5:
                raise ValueError(f"score out of range 1-5: {c}")
        return {c: v[c] for c in CRITERIA}


class Decision(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    context: str = Field(default="", max_length=600)
    options: list[Option] = Field(min_length=2, max_length=6)
    horizon_weight: float = Field(default=0.5, ge=0.0, le=1.0)


def _lens(option: Option, names: tuple[str, ...]) -> float:
    return round(sum(option.scores[c] for c in names) / len(names), 2)


def evaluate(d: Decision) -> dict:
    rows = []
    for o in d.options:
        now = _lens(o, CRITERIA_NOW)
        later = _lens(o, CRITERIA_LATER)
        blended = round((1 - d.horizon_weight) * now + d.horizon_weight * later, 2)
        rows.append({"name": o.name, "now": now, "later": later, "blended": blended, "reversibility": o.reversibility})
    fast = max(rows, key=lambda r: (r["now"], r["later"]))
    durable = max(rows, key=lambda r: (r["later"], r["now"]))
    blended = max(rows, key=lambda r: (r["blended"], r["reversibility"]))
    if fast["name"] == durable["name"]:
        pick, reason = fast, "The fastest option is also the most durable one: no trade-off to manage."
    elif fast["reversibility"] >= 4 and fast["later"] >= durable["later"] - 2.0:
        pick = fast
        reason = f"Ship '{fast['name']}' first: it is easy to reverse (reversibility {fast['reversibility']}/5) and its long-term gap to '{durable['name']}' is {durable['later'] - fast['later']:.2f}, so the cost of being wrong is small."
    else:
        pick = durable if durable["reversibility"] <= fast["reversibility"] or blended["name"] == durable["name"] else blended
        why = f"the fast path '{fast['name']}' is hard to undo (reversibility {fast['reversibility']}/5)" if fast["reversibility"] < 4 else f"the fast path '{fast['name']}' trails on long-term fit by {durable['later'] - fast['later']:.2f}"
        reason = f"Invest in '{pick['name']}' now: {why}."
    return {
        "rows": sorted(rows, key=lambda r: -r["blended"]),
        "fastest": fast["name"],
        "most_durable": durable["name"],
        "recommended": pick["name"],
        "tradeoff": fast["name"] != durable["name"],
        "reason": reason,
        "revisit": revisit_triggers(d, pick["name"]),
    }


def revisit_triggers(d: Decision, picked: str) -> list[str]:
    o = next(x for x in d.options if x.name == picked)
    weakest = sorted(CRITERIA, key=lambda c: o.scores[c])[:2]
    labels = {
        "speed": "delivery on this path slips past one planning cycle",
        "cost": "unit cost per request grows faster than revenue per request",
        "scale": "load reaches 70% of the capacity this choice was sized for",
        "reliability": "the error budget for the service is spent before month end",
        "evolvability": "a second team needs a change that this design cannot take without a rewrite",
    }
    return [f"Revisit if {labels[c]} (weakest area: {c}, scored {o.scores[c]}/5)." for c in weakest]


class Capacity(BaseModel):
    peak_rps: float = Field(gt=0, le=100000)
    tokens_per_request: int = Field(gt=0, le=200000)
    tokens_per_sec_per_replica: float = Field(gt=0, le=100000)
    replica_availability: float = Field(default=0.99, gt=0.5, lt=1.0)
    slo: float = Field(default=0.999, gt=0.5, lt=1.0)
    growth_per_quarter: float = Field(default=0.5, ge=0, le=10)


def _replicas(load_tps: float, per_replica: float) -> int:
    return max(1, math.ceil(load_tps / (per_replica * 0.7)))


def _k_of_n(n: int, k: int, a: float) -> float:
    return sum(math.comb(n, i) * a**i * (1 - a) ** (n - i) for i in range(k, n + 1))


def capacity(c: Capacity) -> dict:
    load = c.peak_rps * c.tokens_per_request
    need = _replicas(load, c.tokens_per_sec_per_replica)
    spare = need
    avail = _k_of_n(need + spare, need, c.replica_availability)
    for extra in range(0, 40):
        avail = _k_of_n(need + extra, need, c.replica_availability)
        if avail >= c.slo:
            spare = extra
            break
    else:
        spare = 40
    horizon = []
    for q in range(0, 5):
        ld = load * (1 + c.growth_per_quarter) ** q
        n = _replicas(ld, c.tokens_per_sec_per_replica)
        horizon.append({"quarter": q, "tokens_per_sec": round(ld), "replicas_needed": n})
    return {
        "load_tokens_per_sec": round(load),
        "replicas_for_load": need,
        "spare_for_slo": spare,
        "replicas_total": need + spare,
        "availability_with_spares": round(_k_of_n(need + spare, need, c.replica_availability), 6),
        "error_budget_minutes_per_month": round((1 - c.slo) * 30 * 24 * 60, 1),
        "slo_met": _k_of_n(need + spare, need, c.replica_availability) >= c.slo,
        "horizon": horizon,
        "single_pool_risk": need + spare == 1,
    }


def decision_record(d: Decision, result: dict, cap: dict | None = None) -> str:
    lines = [
        f"# Decision: {d.title}",
        "",
        "## Context",
        d.context or "(none given)",
        "",
        "## Options scored (1-5, higher is better)",
        "| Option | Speed now | Long-term fit | Blended | Reversibility |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {r['name']} | {r['now']} | {r['later']} | {r['blended']} | {r['reversibility']} |" for r in result["rows"]]
    lines += ["", "## Decision", f"**{result['recommended']}**. {result['reason']}", "", "## Revisit when"]
    lines += [f"- {t}" for t in result["revisit"]]
    if cap:
        lines += ["", "## Capacity check", f"- {cap['replicas_for_load']} replicas for load plus {cap['spare_for_slo']} spare to hold the SLO ({cap['replicas_total']} total).", f"- Error budget: {cap['error_budget_minutes_per_month']} minutes a month."]
    return "\n".join(lines) + "\n"
