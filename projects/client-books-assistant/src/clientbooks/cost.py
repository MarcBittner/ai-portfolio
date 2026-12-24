"""Which model does which job, and what an answer costs. Prices are assumed, token counts are estimated."""
from __future__ import annotations

from functools import lru_cache

from .evals import CASES, STEPS
from .reason import SYSTEM, answer, tokens

# US dollars per million tokens (input, output). Example figures, not a quote from any provider.
PRICES = {"small": (0.15, 0.60), "strong": (3.00, 15.00)}
CACHED_INPUT = 0.1
PLAN_OUT, WORDING_OUT = 40, 90

POLICIES = {
    "Strongest model for everything": lambda hard, open_: ("strong", "strong"),
    "Small model for everything": lambda hard, open_: ("small", "small"),
    "Routed": lambda hard, open_: ("small" if open_ else None, "strong" if hard else "small"),
    "Rules and templates only": lambda hard, open_: (None, None),
}


@lru_cache(maxsize=1)
def workload() -> tuple[tuple[bool, bool, int, int], ...]:
    """Per eval question: is it multi-step, did the rules find no plan, question tokens, context tokens."""
    out = []
    for category, client, question, _ in CASES:
        got = answer(question, client)
        unmatched = got["status"] == "unknown" and "No approved metric" in got["answer"]
        out.append((category == STEPS, unmatched, tokens(question), tokens(got["context"]) if got["figures"] else 0))
    return tuple(out)


def call_cost(tier: str | None, fixed: int, variable: int, out: int, cache: bool) -> float:
    if not tier:
        return 0.0
    price_in, price_out = PRICES[tier]
    prefix = fixed * (CACHED_INPUT if cache else 1)
    return ((prefix + variable) * price_in + out * price_out) / 1_000_000


def report(per_month: int = 10_000, cache: bool = True) -> dict:
    fixed = tokens(SYSTEM)
    rows = []
    for name, route in POLICIES.items():
        total, strong_calls = 0.0, 0
        for hard, open_, asked, context in workload():
            planner, writer = route(hard, open_)
            total += call_cost(planner, fixed, asked, PLAN_OUT, cache)
            if context:
                total += call_cost(writer, fixed, context, WORDING_OUT, cache)
                strong_calls += writer == "strong"
        each = total / len(workload())
        rows.append({"policy": name, "per_answer": each, "per_month": each * per_month, "strong_answers": strong_calls})
    return {"rows": rows, "questions": len(workload()), "prefix_tokens": fixed, "prices": PRICES, "cached_input": CACHED_INPUT,
            "per_month": per_month, "cache": cache}
