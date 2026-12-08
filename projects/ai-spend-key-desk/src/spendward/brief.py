"""Model-written vendor text and the two-week plan. Figures in model text are checked against computed ones."""
from __future__ import annotations

import re

from .llm import chat

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUM.findall(text)}


def negotiation(case: dict, visitor: str = "") -> dict:
    steady, commit, disc = case["steady_monthly"], case["recommended"], round(case["discount"] * 100)
    facts = f"steady usage ${steady:,} per month; proposed commit ${commit:,} per month; asked discount {disc} percent"
    fallback = (f"We run about ${steady:,} a month and it is steady once one-off spikes are removed. "
                f"We can commit to ${commit:,} a month for 12 months at {disc} percent off. "
                "We would like unused commit to roll over one quarter and the rate to apply to new models.")
    if not commit:
        return {"text": f"We run about ${steady:,} a month. Demand is too uncertain to commit; we would like a volume discount review in 90 days.",
                "tier": "offline", "label": "template (no commit recommended, so nothing to draft)"}
    r = chat("You write short vendor emails. Use only the figures given. No greeting, no signature.",
             f"Write three sentences to a model provider proposing a committed-spend deal. Facts: {facts}",
             fallback, visitor, max_tokens=130)
    allowed = numbers(facts) | {12.0, 1.0}
    if r["tier"] != "offline" and numbers(r["text"]) - allowed:
        bad = ", ".join(f"{n:g}" for n in sorted(numbers(r["text"]) - allowed))
        return {"text": fallback, "tier": "offline",
                "label": f"template (the model wrote figures that were never computed: {bad})"}
    return r


def two_weeks(found: list[dict], renew: list[dict], devices: list[str]) -> list[dict]:
    crit = [f for f in found if f["severity"] == "critical"]
    urgent = [r for r in renew if r["status"] != "scheduled"]
    plan = [("Day 1", "Stop the bleeding", [f"{f['kind'].replace('_', ' ')}: {f['subject']}" for f in crit]),
            ("Days 2-3", "Every key gets an owner, a scope and a limit",
             [f"{f['kind'].replace('_', ' ')}: {f['subject']}" for f in found if f["kind"] in ("uncapped_key", "unused_key")]),
            ("Week 1", "Renewals with a notice date close", [f"{r['vendor']}: {r['ask']} (notice by {r['notice_by']})" for r in urgent]),
            ("Week 1", "Device baseline", devices),
            ("Week 2", "Cut waste, then negotiate on the smaller number",
             [f"{f['subject']}: {f['action']} (${f['monthly_usd']:,}/month)" for f in found
              if f["kind"] in ("no_prompt_caching", "batch_eligible", "model_oversized")])]
    return [{"when": w, "goal": g, "items": i or ["nothing found"]} for w, g, i in plan]
