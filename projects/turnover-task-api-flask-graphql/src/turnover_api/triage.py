"""Turns a free-text field or guest message into a typed task suggestion.

An LLM answers when the gateway is reachable; its output is validated against the same enums the database enforces. Anything malformed, or any gateway failure, falls back to keyword rules and the label says so.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .models import PRIORITIES, TASK_TYPES

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "https://llm-gateway.demo.tanglement.ai").rstrip("/")
SYSTEM = f'You triage messages for a short-term rental operations team. Reply with one JSON object only: {{"type": one of {list(TASK_TYPES)}, "priority": one of {list(PRIORITIES)}, "title": under 60 characters}}.'

RULES = [
    (re.compile(r"no (hot )?water|leak|flood|gas|smoke|broken lock|locked out|heater|ac |a/c|no power|not heating|not working", re.I), "maintenance", "urgent"),
    (re.compile(r"dirty|stain|smell|hair|trash|clean", re.I), "cleaning", "normal"),
    (re.compile(r"towel|crib|pillow|blanket|extra|early check|late check", re.I), "guest_request", "normal"),
    (re.compile(r"out of|running low|restock|coffee|toilet paper|soap|supplies", re.I), "restock", "low"),
    (re.compile(r"photo|inspect|damage|checklist", re.I), "inspection", "normal"),
]


def rule_triage(text: str) -> dict:
    for rx, typ, prio in RULES:
        if rx.search(text):
            return {"type": typ, "priority": prio, "title": text.strip().split("\n")[0][:60]}
    return {"type": "maintenance", "priority": "normal", "title": text.strip().split("\n")[0][:60]}


def valid(d: object) -> dict | None:
    if not isinstance(d, dict) or d.get("type") not in TASK_TYPES or d.get("priority") not in PRIORITIES:
        return None
    title = str(d.get("title", "")).strip()[:60]
    return {"type": d["type"], "priority": d["priority"], "title": title} if title else None


def extract_json(text: str) -> dict | None:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return None
    try:
        return valid(json.loads(m.group(0)))
    except ValueError:
        return None


def call_gateway(text: str, visitor: str = "", timeout: float = 20) -> tuple[str, str]:
    req = urllib.request.Request(GATEWAY + "/v1/chat/completions", data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:600]}], "max_tokens": 80}).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", timeout))) as r:  # noqa: S310
        d = json.loads(r.read())
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise OSError("gateway answered from its offline tier")
    return d["choices"][0]["message"]["content"], f"model ({d.get('x_label') or tier})"


def triage(text: str, visitor: str = "", caller=call_gateway) -> dict:
    text = text.strip()[:600]
    try:
        raw, label = caller(text, visitor)
        parsed = extract_json(raw)
        if parsed:
            return {**parsed, "source": label}
        return {**rule_triage(text), "source": "keyword rules (model reply was not valid)"}
    except (urllib.error.URLError, OSError, KeyError, ValueError):
        return {**rule_triage(text), "source": "keyword rules (model unavailable)"}
