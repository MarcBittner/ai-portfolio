"""Review evidence: every claim in a performance-review paragraph must cite evidence about
that engineer, and character judgements are rejected. The model drafts; code checks."""
from __future__ import annotations

import re

from pod_health import llm
from pod_health.data import EVIDENCE, PEOPLE

JUDGEMENT = (
    "attitude", "lazy", "abrasive", "not a culture fit", "culture fit", "emotional", "bossy", "aggressive",
    "young", "old", "nice guy", "great guy", "difficult", "negative person", "doesn't care", "does not care",
)


def evidence_for(who: str) -> list[dict]:
    return [e for e in EVIDENCE if e["who"] == who]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def check(who: str, text: str) -> dict:
    own = {e["id"] for e in evidence_for(who)}
    every = {e["id"] for e in EVIDENCE}
    rows = []
    for s in _sentences(text):
        cited = re.findall(r"\[(E\d+)\]", s)
        flags = []
        if not cited:
            flags.append("no evidence cited")
        for c in cited:
            if c not in every:
                flags.append(f"{c} does not exist")
            elif c not in own:
                flags.append(f"{c} is about someone else")
        low = s.lower()
        flags += [f"character judgement: '{w}'" for w in JUDGEMENT if re.search(rf"\b{re.escape(w)}\b", low)]
        rows.append({"sentence": s, "cited": cited, "flags": flags, "ok": not flags})
    return {"sentences": rows, "ok": bool(rows) and all(r["ok"] for r in rows)}


def template(who: str) -> str:
    ev = evidence_for(who)
    pos = [e for e in ev if e["signal"] == "+"][:2]
    neg = [e for e in ev if e["signal"] == "-"][:2]
    parts = [f"{e['text'].rstrip('.')} [{e['id']}]." for e in pos + neg]
    return " ".join(parts)


def draft(who: str, visitor: str = "") -> dict:
    ev = evidence_for(who)
    name = PEOPLE[who]["name"].split()[0]
    lines = "\n".join(f"[{e['id']}] ({e['signal']}) {e['text']}" for e in ev)
    fb = template(who)
    out = llm.chat("You draft a short, fair performance-review paragraph for an engineering manager. "
                   "Every sentence must cite one or more evidence ids in square brackets, like [E3]. "
                   "Describe what happened, never character. At most 4 sentences.",
                   f"Engineer: {name}.\nEvidence:\n{lines}", fb, visitor, max_tokens=170)
    res = check(who, out["text"])
    if not res["ok"]:
        out = {"text": fb, "tier": "offline", "label": "deterministic template (model draft rejected by the evidence check)"}
        res = check(who, fb)
    return {"draft": out, "check": res, "evidence": ev, "who": who}
