"""Customer friction from call notes: what to fix in the product, the docs, or the rollout. Every item quotes its note."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .data import CUSTOMERS

CATEGORIES: list[tuple[str, str, str]] = [
    ("docs_gap", r"\bdocs?\b|documentation|tutorial|could not find|couldn't find|not documented", "docs"),
    ("feature_request", r"wish|would be great|no way to|need a check|does not support|missing|cannot see|there is no", "product"),
    ("onboarding_friction", r"confusing|had to roll back|had to read|by hand|stuck|cost us|unclear|failing", "solutions engineer"),
    ("security_requirement", r"audit|compliance|\bsso\b|least privilege|hard requirement|security asked", "security review"),
    ("rollout_risk", r"freeze|nobody knows|deadline|before the quarter|pasted a token", "rollout plan"),
]
TOPICS = [("audit_log", r"audit"), ("sso", r"\bsso\b"), ("kubernetes", r"kubernetes|k8s"), ("access_view", r"access view|which identity|folder"),
          ("ci_integration", r"pipeline|\bci\b|deploy"), ("python_batch", r"python|batch"), ("leak_prevention", r"pasted a token|blocks that in review"),
          ("ownership", r"owns what|ownership|share these"), ("rotation_order", r"order to rotate|rotate")]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract_rules(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for n in notes:
        if n["side"] != "customer":
            continue
        for s in sentences(n["text"]):
            for cat, pat, owner in CATEGORIES:
                if re.search(pat, s, re.IGNORECASE):
                    topic = next((t for t, p in TOPICS if re.search(p, s, re.IGNORECASE)), "general")
                    out.append({"note": n["id"], "category": cat, "topic": topic, "quote": s, "owner": owner, "origin": "rules"})
                    break
    return out


def grounded(item: dict[str, Any], notes: list[dict[str, Any]]) -> bool:
    n = next((x for x in notes if x["id"] == item.get("note")), None)
    return bool(n and item.get("quote") and item["quote"] in sentences(n["text"]) and item.get("category") in {c[0] for c in CATEGORIES})


def propose_with_model(notes: list[dict[str, Any]], known: list[dict[str, Any]], visitor: str = "") -> tuple[list[dict[str, Any]], str]:
    text = "\n".join(f"[{n['id']}] {n['text']}" for n in notes if n["side"] == "customer")
    reply = llm.chat("Reply with a JSON list only. Each item: note (id), category (one of docs_gap, feature_request, "
                     "onboarding_friction, security_requirement, rollout_risk), quote (one sentence copied word for word).",
                     text, visitor, max_tokens=220)
    if reply is None:
        return [], llm.source_label(None)
    m = re.search(r"\[.*\]", reply.text, re.DOTALL)
    try:
        raw = json.loads(m.group(0)) if m else []
    except ValueError:
        raw = []
    seen = {(k["note"], k["quote"]) for k in known}
    items = [{**i, "topic": next((t for t, p in TOPICS if re.search(p, i["quote"], re.IGNORECASE)), "general"),
              "owner": next(o for c, _, o in CATEGORIES if c == i["category"]), "origin": "model"}
             for i in raw if isinstance(i, dict) and grounded(i, notes) and (i["note"], i["quote"]) not in seen]
    return items, llm.source_label(reply) if items else llm.source_label(reply, used_fallback=True)


def across_customers() -> dict[str, Any]:
    by_topic: dict[str, list[dict[str, Any]]] = {}
    for cid, c in CUSTOMERS.items():
        for it in extract_rules(c["notes"]):
            by_topic.setdefault(it["topic"], []).append({**it, "customer": cid})
    themes = []
    for t, items in by_topic.items():
        custs = sorted({i["customer"] for i in items})
        themes.append({"topic": t, "customers": custs, "owners": sorted({i["owner"] for i in items}),
                       "items": [{"customer": i["customer"], "note": i["note"], "quote": i["quote"]} for i in items]})
    themes.sort(key=lambda x: (-len(x["customers"]), x["topic"]))
    cats: dict[str, set[str]] = {}
    for t in by_topic.values():
        for i in t:
            cats.setdefault(i["category"], set()).add(i["customer"])
    return {"repeated": [x for x in themes if len(x["customers"]) >= 2], "single": [x for x in themes if len(x["customers"]) < 2],
            "by_category": {k: sorted(v) for k, v in sorted(cats.items())}}
