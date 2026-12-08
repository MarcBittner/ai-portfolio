"""The model phrases the summary. Code builds the facts and a rules text, and rejects model text that names an id or number outside the facts."""

from __future__ import annotations

import re

from orr import llm
from orr.checks import AREAS
from orr.data import SERVICES

SYSTEM = {
    "review": "Write exactly two short sentences, under 40 words in total, summarising an operational readiness review. Copy ids, names and numbers exactly from the facts. Add no other numbers.",
    "incident": "Write exactly two short sentences, under 40 words in total, as an on-call hand-off. Copy ids, names and numbers exactly from the facts. Add no other numbers.",
}


def complete(text: str) -> str:
    text = " ".join(text.split())
    if text.endswith((".", "!", "?")):
        return text
    cut = max(text.rfind(". "), text.rfind("! "), text.rfind("? "))
    return text[:cut + 1] if cut > 0 else ""


def facts(run) -> str:
    if run.kind == "review":
        p = run.payload
        r, pol = p["review"], p["slo"]["policy"]
        weakest = min(r["areas"], key=r["areas"].get)
        gaps = ", ".join(g["id"] for g in p["gaps"][:4]) or "none"
        return (f"Service {run.service} is {r['verdict']} with overall score {r['overall']}. Weakest area: {AREAS[weakest]} ({r['areas'][weakest]}). "
                f"Blockers: {', '.join(r['blockers']) or 'none'}. Top gaps: {gaps}. Error budget policy state: {pol['state']}.")
    v, inc = run.verdict, run.incident
    acts = ", ".join(f"{a['tool']} ({'sent' if a['status'] == 'sent' else 'awaiting approval'})" for a in run.actions) or "no action"
    gap = f" Readiness gap: {run.gap['check']} is {run.gap['status']}." if run.gap else ""
    return f"Alert {inc['alert']['name']} on {inc['service']}. Cause: {v['label']}.{gap} Next: {acts}."


def rules_text(run) -> str:
    if run.kind == "review":
        p = run.payload
        r, pol = p["review"], p["slo"]["policy"]
        weakest = min(r["areas"], key=r["areas"].get)
        tail = f" Blockers to close first: {', '.join(r['blockers'])}." if r["blockers"] else ""
        return (f"{p['service']['name']} is {r['verdict']} (score {r['overall']}); the weakest area is {AREAS[weakest].lower()} at {r['areas'][weakest]}.{tail} "
                f"Its error budget is in the {pol['state']} state.")
    v, inc = run.verdict, run.incident
    if v["escalated"]:
        return f"{inc['alert']['name']} on {inc['service']} could not be tied to one cause: {v['reason']}. The incident commander has been paged."
    nxt = f"Proposed {', '.join(a['tool'] for a in run.actions)}; it waits for approval." if run.actions else "No action is needed."
    gap = f" It matches readiness gap {run.gap['check']} ({run.gap['status']})." if run.gap else ""
    return f"{inc['alert']['name']} on {inc['service']} is most likely {v['label'].lower()} ({v['reason']}).{gap} {nxt}"


def valid(prompt: str, text: str) -> bool:
    if not text.strip() or len(text) > 500:
        return False
    allowed_ids = set(re.findall(r"\b(?:OBS|ALT|RUN|CAP|DEG)\d\b", prompt))
    if not set(re.findall(r"\b(?:OBS|ALT|RUN|CAP|DEG)\d\b", text)) <= allowed_ids:
        return False
    known = {x.lower() for s in SERVICES.values() for x in (s["id"], *s["deps"])}
    named = {m.lower() for m in re.findall(r"\b[a-z]+(?:-[a-z]+)+\b", text, re.I)}
    if not {n for n in named if n in known or n.endswith(("-service", "-api", "-scheduler", "-pooler", "-fanout", "-runtime"))} <= {k for k in known if k in prompt.lower()}:
        return False
    return set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", prompt))


def narrate(run, visitor: str) -> dict:
    prompt = facts(run)
    if llm.configured():
        try:
            ans = llm.chat(SYSTEM[run.kind], prompt, visitor=visitor, max_tokens=60, timeout=25)
            text = complete(ans.text)
            if valid(prompt, text):
                return {"text": text, "source": "model", "tier": ans.tier, "label": ans.label}
            return {"text": rules_text(run), "source": "rules", "tier": "rules", "label": f"model text from {ans.label} named something outside the facts, so it was dropped"}
        except llm.LLMUnavailable as exc:
            return {"text": rules_text(run), "source": "rules", "tier": "rules", "label": f"model unavailable: {exc}"}
    return {"text": rules_text(run), "source": "rules", "tier": "rules", "label": "no model configured: written by rules"}
