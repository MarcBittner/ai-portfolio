"""Cost per investigation: model tokens by tier plus infrastructure. Prices are stated assumptions, set at the top so they can be changed."""

from __future__ import annotations

from . import agent, evaluate

PRICE_PER_MTOK = {"small": (0.25, 1.25), "large": (3.0, 15.0)}
TOKENS = {"plan": ("small", 600, 80), "summarize": ("small", 900, 200), "determine": ("large", 2000, 300)}
WORKER_PER_SECOND = 0.0000115
QUERY_COST = 0.0004
WORKER_SECONDS = 46
BUDGET_PER_INVESTIGATION = 0.05
ANALYST_MINUTES = 15
ANALYST_PER_HOUR = 60


def model_cost(tier: str, tin: int, tout: int) -> float:
    pin, pout = PRICE_PER_MTOK[tier]
    return (tin * pin + tout * pout) / 1_000_000


def breakdown(use_large: bool) -> dict:
    lines = {}
    for step, (tier, tin, tout) in TOKENS.items():
        if step == "determine" and not use_large:
            tier = "small"
        lines[f"model: {step} ({tier})"] = model_cost(tier, tin, tout)
    lines["infrastructure: worker time"] = WORKER_SECONDS * WORKER_PER_SECOND
    lines[f"infrastructure: {len(agent.TOOLS)} data queries"] = len(agent.TOOLS) * QUERY_COST
    return {k: round(v, 5) for k, v in lines.items()}


def report(threshold: float, per_day: int, routed: bool = True) -> dict:
    results = evaluate.run_all()
    hard = sum(1 for r in results if agent.decide(r, threshold) == "human_review")
    large_share = hard / len(results) if routed else 1.0
    cheap, dear = breakdown(False), breakdown(True)
    per_inv = (1 - large_share) * sum(cheap.values()) + large_share * sum(dear.values())
    always_large = sum(dear.values())
    manual = ANALYST_MINUTES / 60 * ANALYST_PER_HOUR
    return {
        "threshold": threshold, "alerts_per_day": per_day, "routed": routed, "large_model_share": round(large_share, 3),
        "per_investigation": round(per_inv, 5), "always_large": round(always_large, 5), "saved_by_routing_pct": round(100 * (1 - per_inv / always_large), 1),
        "within_budget": per_inv <= BUDGET_PER_INVESTIGATION, "budget": BUDGET_PER_INVESTIGATION,
        "per_day": round(per_inv * per_day, 2), "per_month": round(per_inv * per_day * 30, 2),
        "manual_triage_per_alert": manual, "breakdown_cheap": cheap, "breakdown_large": dear,
        "assumptions": {"price_per_million_tokens": PRICE_PER_MTOK, "worker_per_second": WORKER_PER_SECOND, "query": QUERY_COST,
                        "analyst": f"{ANALYST_MINUTES} min at ${ANALYST_PER_HOUR}/h"},
    }
