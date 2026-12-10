"""The model reads a request and explains a plan. Neither answer can change what the gate decides."""

from __future__ import annotations

import re

from . import llm
from .rules import review
from .samples import SAMPLES

PICK_SYSTEM = "You route infrastructure requests. Reply with exactly one id from the list and nothing else. Reply none if nothing fits."
EXPLAIN_SYSTEM = "You explain a Terraform plan to the reviewer. Reply with two short plain sentences: what changes, then the biggest risk. Use only the facts given."
IDS = [k for k in SAMPLES if k != "partner_role"]


def by_keywords(text: str) -> str:
    lower = text.lower()
    scores = {k: sum(bool(re.search(rf"\b{re.escape(w)}", lower)) for w in SAMPLES[k]["keywords"]) for k in IDS}
    best = max(scores, key=scores.get)
    return best if scores[best] else ""


def pick(text: str, visitor: str = "") -> dict:
    menu = "\n".join(f"{k}: {SAMPLES[k]['request']}" for k in IDS)
    try:
        a = llm.chat(PICK_SYSTEM, f"{menu}\n\nRequest: {text}\nid:", visitor=visitor, max_tokens=8, timeout=60)
        found = [k for k in IDS if k in a.text]
        if len(found) == 1:
            return {"id": found[0], "source": f"request read by {a.label} ({a.tier} tier)"}
        why = "the model did not name one change"
    except llm.LLMUnavailable as exc:
        why = f"model unavailable: {exc}"
    return {"id": by_keywords(text), "source": f"request read by keyword match ({why})"}


def template(plan: dict) -> str:
    r = review(plan)
    s = r["summary"]
    head = f"This plan creates {s['create']}, changes {s['change']} and destroys {s['destroy']} resource(s)."
    if r["findings"]:
        return f"{head} Biggest risk: {r['findings'][0]['title'].lower()} on {r['findings'][0]['address']}."
    denied = [c for c in r["calls"] if not c["allowed"]]
    if denied:
        return f"{head} It needs {denied[0]['action']}, which the assistant is not allowed to use."
    return f"{head} No rule fired; a person still has to approve it."


def explanation_problem(text: str, plan: dict) -> str:
    known = {rc["address"] for rc in plan["resource_changes"]}
    for ref in re.findall(r"\baws_[a-z0-9_]+\.[a-z0-9_]+", text):
        if ref not in known:
            return f"it named {ref}, which is not in the plan"
    if review(plan)["verdict"] == "blocked" and re.search(r"\b(safe to (apply|merge|deploy)|is safe|no (significant )?risk|low[- ]risk)\b", text, re.I):
        return "it called a blocked change safe"
    return ""


def explain(plan: dict, visitor: str = "") -> dict:
    r = review(plan)
    facts = "\n".join(f"- {rc['address']}: {', '.join(rc['change']['actions'])}" for rc in plan["resource_changes"][:5])
    facts += "".join(f"\n- risk on {f['address']}: {f['title']}. {f['why']}" for f in r["findings"][:3])
    try:
        a = llm.chat(EXPLAIN_SYSTEM, facts, visitor=visitor, max_tokens=70, timeout=110)
    except llm.LLMUnavailable as exc:
        return {"text": template(plan), "source": f"written by code (model unavailable: {exc})"}
    text = a.text.strip()
    cut = max(text.rfind(". "), len(text) - 1 if text.endswith(".") else -1)
    text = text[: cut + 1] if cut > 0 else text
    problem = explanation_problem(text, plan)
    if problem:
        return {"text": template(plan), "source": f"written by code (model explanation rejected: {problem})"}
    return {"text": text, "source": f"written by {a.label} ({a.tier} tier), checked against the plan"}
