"""Draft an answer to an auditor or customer from the linked controls, then check the draft before showing it."""
from __future__ import annotations

import re

from . import data, engine, llm

SYSTEM = (
    "You draft a security compliance answer for an auditor. Use only the FACTS. "
    "One short plain sentence for each fact, and end every sentence with its evidence id in brackets, like [E01]. "
    "For a fact marked GAP, start the sentence with 'Gap:' and name the people or laptops the fact names."
)
OVERCLAIM = re.compile(r"\b(yes|fully|compliant|all|every|always|no (?:gaps|exceptions|issues))\b", re.I)
SUBJECTS = [u["name"] for u in data.users()] + [d["id"] for d in data.devices()]
ADMITS = re.compile(r"\b(not|no|gap|except|exception|overdue|stale|missing|without|pending|open|yet|still)\b", re.I)


def facts(rows: list[dict]) -> list[str]:
    lines = []
    for r in rows:
        ids = ", ".join(e["id"] for e in r["evidence"])
        state = {"ready": "operating", "failing": "GAP", "stale evidence": "GAP (evidence out of date)"}[r["status"]]
        detail = "; ".join(r["exceptions"]) or "; ".join(
            f"{e['title']}, collected {e['collected']}" for e in r["evidence"])
        lines.append(f"{r['title']} [{ids}]: {state}. {detail.rstrip('.')}.")
    return lines


def template(rows: list[dict]) -> str:
    parts = []
    for r in rows:
        ids = " ".join(f"[{e['id']}]" for e in r["evidence"])
        if r["status"] == "ready":
            parts.append(f"{r['title']}: operating, shown by {ids}.")
        elif r["status"] == "failing":
            parts.append(f"{r['title']}: open gap. {'; '.join(r['exceptions']).rstrip('.')}. {ids}")
        else:
            parts.append(f"{r['title']}: open gap, the evidence is out of date. {ids}")
    return " ".join(parts)


def unnamed(text: str, rows: list[dict]) -> list[str]:
    """Controls whose draft speaks of a gap without saying which person or laptop it is, so one reads as all."""
    out = []
    for r in rows:
        who = [w for w in SUBJECTS if any(w in e for e in r["exceptions"])]
        if who and not any(w in text for w in who):
            out.append(r["id"])
    return out


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for part in re.split(r"(?<=[.!?])\s+", text.strip()):
        if out and not re.sub(r"\[?E\d{2}\]?|[\s.,;:]", "", part):
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def problems(text: str, rows: list[dict]) -> list[str]:
    allowed = {e["id"] for r in rows for e in r["evidence"]}
    cited = set(re.findall(r"\bE\d{2}\b", text))
    out = []
    if not cited:
        out.append("cites no evidence")
    if cited - allowed:
        out.append("cites evidence that is not in this request: " + ", ".join(sorted(cited - allowed)))
    if any(r["status"] != "ready" for r in rows):
        if not ADMITS.search(text):
            out.append("does not admit the open gap")
        if re.match(r"\s*yes\b", text, re.I) or re.search(r"\b(?:are|is|we are) (?:fully )?compliant\b", text, re.I):
            out.append("claims compliance while a control is not ready")
    elif re.search(r"\b(gap|not operating|fail)", text, re.I):
        out.append("reports a gap the evidence does not show")
    gap_ids = {e["id"] for r in rows if r["status"] != "ready" for e in r["evidence"]}
    if any(gap_ids & set(re.findall(r"\bE\d{2}\b", part)) and not ADMITS.search(part) for part in sentences(text)):
        out.append("presents a gap as working in one of its sentences")
    if unnamed(text, rows):
        out.append("does not say who or what is affected for " + ", ".join(unnamed(text, rows)))
    known = " ".join(facts(rows))
    invented = [n for n in re.findall(r"\b\d+(?:\.\d+)?\b", re.sub(r"\bE\d{2}\b", "", text)) if n not in known]
    if invented:
        out.append("states a number the evidence does not contain: " + ", ".join(invented[:3]))
    return out


def draft(state: dict, request_id: str, visitor: str = "", use_model: bool = True) -> dict:
    request = next((r for r in data.REQUESTS if r[0] == request_id), None)
    if request is None:
        raise KeyError(request_id)
    rows = [r for r in engine.control_rows(state) if r["id"] in request[3]]
    base = {"id": request_id, "facts": facts(rows), "rejected": [], "model_text": ""}
    fallback = {**base, "text": template(rows)}
    if not use_model:
        return {**fallback, "source": "written by rules (model limit for this visit reached)"}
    prompt = f"QUESTION: {request[2]}\nFACTS:\n" + "\n".join(base["facts"])
    try:
        reply = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=140)
    except llm.LimitReached:
        return {**fallback, "source": "written by rules (the free model is busy or at its limit)"}
    if reply is None:
        return {**fallback, "source": "written by rules (no model answered)"}
    bad = problems(reply.text, rows)
    if bad:
        return {**fallback, "rejected": bad, "model_text": reply.text,
                "source": "written by rules (the model's draft failed the check)"}
    return {**base, "text": reply.text, "source": llm.source_label(reply)}
