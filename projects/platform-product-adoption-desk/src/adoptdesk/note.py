"""Rollout announcement. Code writes every fact; a model may add why it matters, with no numbers or names."""
import re

from adoptdesk import gateway
from adoptdesk.fleet import CLUSTERS

AUDIENCES = {
    "teams": ("an engineer on an application team", "If your cluster is held, reply with a date or ask us to pair."),
    "leadership": ("an engineering director", "We need your call on any team that objects."),
}
NAMES = sorted({c["name"] for c in CLUSTERS} | {c["team"] for c in CLUSTERS})


def facts(plan: dict) -> str:
    first = ", ".join(c["name"] for c in plan["waves"][0]["clusters"]) or "none"
    held = ", ".join(sorted({h["team"] for h in plan["held"]}))
    return (f"{plan['title']}: {plan['scheduled']} of {plan['total']} clusters are scheduled and {len(plan['held'])} are held back"
            + (f" (teams: {held})" if held else "")
            + f". We start with {first}. Any cluster over 1% errors stops later waves.")


def check(text: str) -> str:
    if re.search(r"\d|\b(one|two|three|four|five|first|second|today|tonight|tomorrow|monday|friday|week|month)\b", text, re.I):
        return "states a number or a date"
    for name in NAMES:
        # team names such as "warehouse" are ordinary words, so only a name used as one is refused
        pattern = rf"\b{name}\b" if "-" in name else rf"\b{name} (team|cluster)s?\b|\bteam {name}\b"
        if re.search(pattern, text, re.I):
            return f"names a cluster or team: {name}"
    if not 40 <= len(text) <= 450:
        return "wrong length"
    if text[-1] not in ".!" or "\n" in text or re.search(r"^(dear|subject|hi |hello)|\*\*", text, re.I):
        return "not a plain finished paragraph"
    return ""


def draft(plan: dict, audience: str, use_model: bool, visitor: str = "") -> dict:
    reader, ask = AUDIENCES[audience]
    out = {"facts": f"{facts(plan)} {ask}", "why": "", "by": "template",
           "model": {"error": "", "rejected": "", "tier": "", "label": "", "draft": ""}}
    if not use_model:
        return out
    system = (f"In two short sentences, tell {reader} why this platform change is worth making. "
              "Plain text, no greeting, no numbers, no dates, no names.")
    try:
        text, tier, lab = gateway.chat(system, f"Change: {re.sub(r' to Kubernetes.*', ' of Kubernetes', plan['title'])}",
                                       visitor, max_tokens=90)
    except gateway.GatewayError as e:
        out["model"]["error"] = str(e)
        return out
    text = text.strip().strip('"')
    reason = check(text)
    out["model"].update(tier=tier, label=lab, rejected=reason, draft=text)
    if not reason:
        out.update(why=text, by="model")
    return out
