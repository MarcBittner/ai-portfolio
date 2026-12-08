"""Model calls. Both are advisory: the second opinion never changes the routing, and the reply
is built from the retrieved article or the triage result, with a template when the model fails."""
from __future__ import annotations

from . import llm

TYPES = ["incident", "service_request", "change", "problem"]
SYS_TYPE = "Classify the IT support message. Answer with exactly one word: incident, service_request, change or problem."


def second_opinion(text: str, rule_type: str, visitor: str) -> dict:
    out = llm.chat(SYS_TYPE, text[:400], "", visitor, max_tokens=6)
    if out["tier"] == "offline":
        return {"model_type": None, "agrees": None, "tier": "offline", "label": out["label"]}
    word = out["text"].lower().replace(" ", "_")
    found = next((t for t in TYPES if t in word), None)
    return {"model_type": found, "agrees": None if found is None else found == rule_type, "tier": out["tier"], "label": out["label"]}


def reply(detail: dict, visitor: str) -> dict:
    tr, art = detail["triage"], detail["deflection"]
    if art:
        fallback = f"Hi, this looks covered by {art['id']} ({art['title']}): {art['body']}"
        sysm = "You write short, friendly IT support replies. Use only the article text. Max 3 sentences. Do not add steps that are not in the article."
        prompt = f"Article {art['id']}: {art['title']}. {art['body']}\n\nEmployee message: {detail['summary']}"
    else:
        fallback = (f"Thanks, we have logged {detail['id']} as {tr['type'].replace('_', ' ')} ({tr['priority']}). "
                    f"{tr['queue']} will respond within {tr['sla']['first_response_min']} minutes.")
        sysm = "You write short, friendly IT support replies. Max 2 sentences. Use only the facts given."
        prompt = (f"Employee message: {detail['summary']}\nFacts: ticket {detail['id']}, {tr['type']}, priority {tr['priority']}, "
                  f"queue {tr['queue']}, first response within {tr['sla']['first_response_min']} minutes.")
    out = llm.chat(sysm, prompt, fallback, visitor, max_tokens=110)
    if art and art["id"] not in out["text"]:
        out["text"] = f"{out['text']} (Source: {art['id']})"
    out["source"] = art["id"] if art else None
    return out
