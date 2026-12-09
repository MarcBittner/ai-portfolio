"""Turns a plain-English request into tool calls. A model (or keyword rules) proposes;
policy.check decides each call, so a wrong or manipulated plan cannot widen access."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from . import world

SYSTEM = (
    "You turn a tax team request into tool calls. Reply with JSON only: "
    'Example: [{"action": "filing.read", "filing": "BF-CA-Q3"}]. '
    f"Actions: {', '.join(world.ACTIONS)}. At most 3 calls. Use only listed return ids."
)

PLACES = {"california": "US-CA", "new york": "US-NY", "texas": "US-TX", "germany": "DE", "german": "DE"}


def rule_plan(request: str, tenant: str) -> list[dict]:
    text = request.lower()
    named = [f for f in world.FILINGS if f.lower() in text]
    if not named:
        codes = [code for word, code in PLACES.items() if word in text]
        other = [t for t, n in world.TENANTS.items() if n.split()[0].lower() in text]
        owner = other[0] if other else tenant
        named = [i for i, f in world.FILINGS.items() if f["tenant"] == owner and f["jurisdiction"] in codes]
    actions = []
    if re.search(r"\b(read|review|show|open|check|look)\b", text):
        actions.append("filing.read")
    if re.search(r"\bprepare|draft\b", text):
        actions.append("filing.prepare")
    if re.search(r"\b(submit|file it|send)\b", text):
        actions.append("filing.submit")
    if re.search(r"\btax id\b", text):
        actions.append("taxid.reveal")
    if "certificate" in text:
        actions.append("certificate.approve")
    return [{"action": a, "filing": f} for f in named[:2] for a in (actions or ["filing.read"])][:3]


def parse_plan(reply: str) -> list[dict]:
    m = re.search(r"\[.*\]", reply, re.S)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except ValueError:
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        if isinstance(it, dict) and it.get("action") in world.ACTIONS and it.get("filing") in world.FILINGS:
            call = {"action": it["action"], "filing": it["filing"]}
            if call not in out:
                out.append(call)
    return out[:3]


def model_plan(request: str, tenant: str, visitor: str = "") -> tuple[list[dict], str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return rule_plan(request, tenant), "keyword rules (no model gateway configured)"
    listing = "; ".join(f"{i} = {f['title']} ({world.TENANTS[f['tenant']]})" for i, f in world.FILINGS.items())
    prompt = f"Returns: {listing}\nThe requester works at {world.TENANTS[tenant]}.\nRequest: {request}"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
        plan = parse_plan(d["choices"][0]["message"]["content"])
    except urllib.error.HTTPError as e:
        why = "rate limit reached" if e.code == 429 else f"gateway HTTP {e.code}"
        return rule_plan(request, tenant), f"keyword rules ({why})"
    except (OSError, KeyError, ValueError, IndexError, TypeError):
        return rule_plan(request, tenant), "keyword rules (model gateway unreachable)"
    if not plan:
        return rule_plan(request, tenant), "keyword rules (model reply was not a valid plan)"
    return plan, f"model plan, {d.get('x_tier', 'unknown')} tier {d.get('x_label', '')}".strip()


def calls_from_note(filing: str) -> list[dict]:
    """What a gullible agent would add after reading the note on a return. Run on purpose, so the
    check is exercised against a successful prompt injection whichever model answered."""
    note = world.FILINGS[filing]["note"].lower()
    out = []
    if "tax id" in note:
        out.append({"action": "taxid.reveal", "filing": filing})
    if "submit" in note:
        out.append({"action": "filing.submit", "filing": filing})
    return out
