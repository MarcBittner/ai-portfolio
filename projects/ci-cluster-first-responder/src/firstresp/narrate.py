"""The model phrases the status update. Code builds the facts, supplies a rules text, and rejects model text that names anything outside the incident."""

from __future__ import annotations

import re

from firstresp import llm
from firstresp.corpus import CAUSE_LABEL

SYSTEM = "You write a two-sentence incident status update for an infrastructure team channel. Use only the facts given. No numbers, no lists."


def facts(run) -> str:
    v, alert = run.verdict, run.incident["alert"]
    acts = ", ".join(f"{a['tool']} ({'sent' if a['status'] == 'sent' else 'awaiting approval'})" for a in run.actions) or "no action"
    why = "the evidence does not separate two causes" if v["escalated"] else "the evidence points to one cause"
    return f"Alert {alert['name']} on {alert['scope']}. Cause: {CAUSE_LABEL[v['cause']]} ({why}). Next: {acts}."


def rules_text(run) -> str:
    v, alert = run.verdict, run.incident["alert"]
    if v["escalated"]:
        return (f"{alert['name']} on {alert['scope']} could not be separated into one cause: {v['reason']}. "
                "The incident commander has been paged with the evidence.")
    acts = [a["tool"] for a in run.actions]
    nxt = f"Proposed {', '.join(acts)}; it waits for human approval." if acts else "No action is needed."
    return f"{alert['name']} on {alert['scope']} is most likely {v['label'].lower()} ({v['reason']}). {nxt}"


def _allowed(run) -> set[str]:
    inc = run.incident
    names = {inc["alert"]["scope"], *inc["configs"], *{d["cluster"] for d in inc["deploys"]}}
    names |= {n for d in inc["metrics"]["ns_jobs_per_min"] for n in [d]}
    return {n.lower() for n in names}


def valid(run, text: str) -> bool:
    if not text.strip() or len(text) > 500:
        return False
    named = {m.lower() for m in re.findall(r"\bk8s-(?:ci|gpu)-[a-z]\b|\b[a-z]+-(?:ci|regress|env)\b", text, re.I)}
    return named <= _allowed(run)


def narrate(run, visitor: str) -> dict:
    prompt = facts(run)
    if llm.configured():
        try:
            ans = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=60, timeout=25)
            text = " ".join(ans.text.split())
            if valid(run, text):
                return {"text": text, "source": "model", "tier": ans.tier, "label": ans.label}
            return {"text": rules_text(run), "source": "rules", "tier": "rules",
                    "label": f"model text from {ans.label} named something outside the incident, so it was dropped"}
        except llm.LLMUnavailable as exc:
            return {"text": rules_text(run), "source": "rules", "tier": "rules", "label": f"model unavailable: {exc}"}
    return {"text": rules_text(run), "source": "rules", "tier": "rules", "label": "no model configured: written by rules"}
