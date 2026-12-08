"""The incident note: facts computed by code, wording by the model, numbers checked."""

from __future__ import annotations

from . import llm

SYSTEM = ("You write an infrastructure incident update for a CTO. Two short sentences, plain words. "
          "Use only the facts given and no other numbers.")
MAX_TOKENS = 80
ACTION = {"page": "page the on-call engineer now and freeze deploys for this brand",
          "ticket": "open a ticket for this week; no one is woken up",
          "none": "no alert; keep watching"}


def facts(result: dict) -> str:
    firing = next((c for c in result["checks"] if c["firing"]), None)
    burn = (f"Burn rate {firing['long_burn']} times budget over {firing['long']}" if firing
            else "No burn-rate rule firing")
    return (f"Brand: {result['brand']}. Situation: {result['title']}. {burn}. "
            f"Error budget used: {result['budget_spent_pct']}%. Decision: {ACTION[result['severity']]}.")


def write(result: dict, visitor: str = "") -> dict:
    given = facts(result)
    text, tier, label = llm.chat(SYSTEM, given, MAX_TOKENS, visitor)
    if not text:
        return {"text": given, "tier": tier, "label": label}
    if not llm.grounded(text, given):
        return {"text": given, "tier": tier, "label": f"{label}: draft rejected (number not in the facts), facts shown"}
    return {"text": text, "tier": tier, "label": label}
