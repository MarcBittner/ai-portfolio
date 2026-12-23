"""Candidate automations. Each returns (answer, confidence).

"first" is the day-one keyword prototype. "team" adds what the staff taught us about how they decide.
"""

import json
import os
import re
import urllib.request

PARTS_FIRST = {
    "capacitor": r"capacitor",
    "contactor": r"contactor",
    "refrigerant": r"refrigerant|410a",
    "blower_motor": r"blower motor",
    "ignitor": r"ignitor",
    "flame_sensor": r"flame sensor",
    "drain_clear": r"cleared (condensate|drain)",
    "condensate_pump": r"pump",
    "filter": r"filter",
    "expansion_valve": r"txv",
    "hard_start": r"hard start",
}
PARTS_TEAM = PARTS_FIRST | {
    "capacitor": r"capacitor|\bcap\b",
    "refrigerant": r"refrigerant|410a|weighed in charge|gassed",
    "ignitor": r"ignitor|\bhsi\b",
    "drain_clear": r"cleared (condensate|drain)|drain plugged|blew it out",
    "condensate_pump": r"(replaced|installed)\b[^.]*\bpump|pump (replaced|installed)",
}
NOT_DONE = r"recommend|declined|quoted|did not|not installed|reading fine|tested good"

ROUTES_FIRST = [
    ("book_today", r"no heat|leak|gas|not working|quit|broken"),
    ("quote_visit", r"price|quote|estimate|cost|how much|replace"),
    ("nurture", r"maintenance|tune-up|service"),
]
ROUTES_TEAM = [
    ("not_ours", r"gutter|electrician|hiring|sell .*leads"),
    ("nurture", r"not broken|no rush|maintenance plan|tune-up|next year"),
    ("book_today", (r"no heat|cold air|smell gas|leaking|quit|won't start|freeze|shutting off|cooler|toddler|newborn|"
                    r"oxygen|getting colder|\btoday\b|\btonight\b")),
    ("quote_visit", r"price|quote|estimate|cost|how much"),
]


def quote_lines(note: str, version: str) -> tuple[list[str], float]:
    text = note.lower()
    if version == "first":
        found = sorted(k for k, p in PARTS_FIRST.items() if re.search(p, text))
        return found, 0.9 if found else 0.5
    found = set()
    skipped = False
    for clause in re.split(r"[.,;]", text):
        if re.search(NOT_DONE, clause):
            skipped = True
            continue
        found |= {k for k, p in PARTS_TEAM.items() if re.search(p, clause)}
    if not found:
        return [], 0.3
    return sorted(found), 0.8 if skipped else 0.9


def lead_route(message: str, version: str) -> tuple[str, float]:
    text = message.lower()
    hits = [route for route, pattern in (ROUTES_FIRST if version == "first" else ROUTES_TEAM)
            if re.search(pattern, text)]
    if not hits:
        return "nurture", 0.4
    # The team's list is in priority order, so an overlap costs a little confidence rather than all of it.
    return hits[0], 0.9 if len(hits) == 1 else 0.75


def credit_code(memo: str, version: str) -> tuple[str, float]:
    text = memo.lower()
    rules = [("warranty_recovery", r"core|warranty"), ("vendor_rebate", r"rebate|loyalty"),
             ("inventory_return", r"return|restock"), ("price_correction", r"price correction")]
    if version == "team":
        rules.append(("inventory_return", r"damaged in transit"))
    hits = [code for code, pattern in rules if re.search(pattern, text)]
    if not hits:
        return "price_correction", 0.4
    return hits[0], 0.9 if len(hits) == 1 else 0.6


def model_answer(instruction: str, text: str, allowed: list[str], many: bool, opener=urllib.request.urlopen):
    """Ask an OpenAI-compatible endpoint. Anything outside the allowed answers goes to a person."""
    body = {
        "model": os.environ.get("LLM_MODEL", "default"),
        "messages": [
            {"role": "system", "content": f"{instruction} Reply with JSON {{\"answer\": [...], \"confidence\": 0-1}}."
                                          f" Allowed values: {', '.join(allowed)}."},
            {"role": "user", "content": text},
        ],
    }
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}"}
    request = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/chat/completions",
                                     json.dumps(body).encode(), headers)
    try:
        with opener(request, timeout=20) as response:
            reply = json.loads(json.load(response)["choices"][0]["message"]["content"])
        answer = reply["answer"] if isinstance(reply["answer"], list) else [reply["answer"]]
        confidence = float(reply["confidence"])
        if not answer or any(a not in allowed for a in answer) or (not many and len(answer) != 1):
            raise ValueError("answer outside the allowed values")
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        return ([] if many else allowed[0]), 0.0
    return (sorted(answer) if many else answer[0]), max(0.0, min(confidence, 1.0))
