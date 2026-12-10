"""A model reads the partner's own words; code decides what is allowed to come out of that."""

from __future__ import annotations

import json
import re

from . import llm
from .data import CAPABILITIES, GAPS, SCOPES

SCOPE_WORDS = {
    "games:read": ["game", "schedule", "score", "reminder"],
    "games:write": ["postpone", "reschedule", "cancel", "change"],
    "roster:read": ["player", "roster", "lineup", "jersey", "child"],
    "guardians.contact:read": ["text", "email", "sms", "phone", "call"],
    "payments:read": ["payment", "fee", "dues", "registration"],
    "coaches:read": ["coach"],
}


def _json(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def rule_scopes(pitch: str) -> list[str]:
    text = pitch.lower()
    return sorted(s for s, words in SCOPE_WORDS.items()
                  if any(re.search(rf"\b{w}", text) for w in words))


def scope_review(pitch: str, requested: list[str], use_model: bool, visitor: str = "") -> dict:
    reply, needed, rejected = None, None, False
    if use_model:
        catalogue = "\n".join(f"{k}: {v}" for k, v in SCOPES.items())
        reply = llm.chat(
            "You review permissions for a third-party app. Pick the smallest set of scopes the "
            'description needs. Answer only JSON: {"scopes": ["..."]}\nScopes:\n' + catalogue,
            f"App description: {pitch}", visitor, 120)
        if reply:
            value = _json(reply.text)
            got = value.get("scopes") if value else None
            if isinstance(got, list) and got and all(isinstance(s, str) and s in SCOPES for s in got):
                needed = sorted(set(got))
            else:
                rejected = True
    if needed is None:
        needed = rule_scopes(pitch)
    over = sorted(set(requested) - set(needed))
    return {"needed": needed, "grant": sorted(set(requested) & set(needed)), "over_asked": over,
            "missing": sorted(set(needed) - set(requested)),
            "source": llm.source_label(reply, rejected)}


def rule_match(request: str) -> str:
    text = request.lower()
    scored = {k: sum(w in text for w in g["words"]) for k, g in GAPS.items()}
    scored |= {k: sum(w in text for w in words) for k, (_, words) in CAPABILITIES.items()}
    best = max(scored, key=scored.get)
    return best if scored[best] else "unknown"


def triage(request: str, use_model: bool, visitor: str = "") -> dict:
    reply, match, rejected = None, None, False
    if use_model:
        options = [f"{k}: already shipped, {v[0]}" for k, v in CAPABILITIES.items()]
        options += [f"{k}: not built yet, {g['title']}" for k, g in GAPS.items()]
        reply = llm.chat(
            'Match a partner request to exactly one id. Answer only JSON: {"id": "..."} '
            'Use "unknown" if none fits.\n' + "\n".join(options),
            request, visitor, 60)
        if reply:
            value = _json(reply.text)
            got = value.get("id") if value else None
            if got == "unknown" or got in CAPABILITIES or got in GAPS:
                match = got
            else:
                rejected = True
    if match is None:
        match = rule_match(request)
    out = {"id": match, "source": llm.source_label(reply, rejected)}
    if match in CAPABILITIES:
        return out | {"kind": "shipped", "title": CAPABILITIES[match][0]}
    if match in GAPS:
        g = GAPS[match]
        return out | {"kind": "gap", "title": g["title"], "partners_asking": g["asking"],
                      "weeks": g["weeks"], "risk": g["risk"], "backlog": backlog(match)}
    return out | {"kind": "unknown", "title": "No match: a person should read this one"}


def backlog(highlight: str = "") -> list[dict]:
    rows = [{"id": k, "title": g["title"], "partners_asking": g["asking"], "weeks": g["weeks"],
             "score": round(g["asking"] / g["weeks"], 2), "this_one": k == highlight}
            for k, g in GAPS.items()]
    return sorted(rows, key=lambda r: -r["score"])
