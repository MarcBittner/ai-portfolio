"""Offline stand-ins for two models. Deterministic: a fault is a pure function of (model, case, attempt), so every run repeats.

The primary model reads its category rules from the prompt text, so editing the prompt changes its answers.
The fallback is cheaper, faster and rarely malformed, but it never reads priority nuance.
"""
from __future__ import annotations

import hashlib
import json
import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URGENT = ("urgent", "asap", "down", "locked out", "breach", "now")
SLOW = ("slow", "broken", "cannot", "stopped", "flicker")
FAULT_MODES = ("prose", "prose", "bad_enum", "truncated", "bad_email", "timeout")
MODELS = {
    "primary": {"fault_rate": 0.33, "latency": 900, "price_in": 3.0, "price_out": 15.0},
    "fallback": {"fault_rate": 0.06, "latency": 350, "price_in": 0.25, "price_out": 1.25},
}


class ModelTimeout(Exception):
    pass


def _h(*parts) -> float:
    d = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(d[:6], "big") / 2**48


def parse_rules(prompt: str) -> list[tuple[str, list[str]]]:
    rules = []
    for line in prompt.splitlines():
        if ":" in line:
            cat, kws = line.split(":", 1)
            cat = cat.strip().lower()
            if cat:
                rules.append((cat, [k.strip().lower() for k in kws.split(",") if k.strip()]))
    return rules


def classify(prompt: str, text: str) -> str:
    low = text.lower()
    best, best_n = "other", 0
    for cat, kws in parse_rules(prompt):
        n = sum(1 for k in kws if k in low)
        if n > best_n:
            best, best_n = cat, n
    return best


def priority(text: str, nuance: bool, category: str = "") -> str:
    low = text.lower()
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in URGENT) or (nuance and category == "security"):
        return "p1"
    if nuance and any(w in low for w in SLOW):
        return "p2"
    return "p3"


def email_in(text: str) -> str:
    found = EMAIL.findall(text)
    return found[-1] if found else ""


def fault_for(model: str, key: str, attempt: int, repair: bool, outage: bool) -> str | None:
    if outage and model == "primary":
        return "timeout"
    rate = MODELS[model]["fault_rate"] * (0.5 if repair else 1.0)
    if _h("roll", model, key, attempt) >= rate:
        return None
    return FAULT_MODES[int(_h("mode", model, key, attempt) * len(FAULT_MODES))]


def call(model: str, prompt: str, text: str, key: str, attempt: int, repair: bool = False, outage: bool = False) -> dict:
    cfg = MODELS[model]
    tokens_in = (len(prompt) + len(text)) // 4 + (60 if repair else 0)
    fault = fault_for(model, key, attempt, repair, outage)
    if fault == "timeout":
        raise ModelTimeout(f"{model} timed out after 3000 ms")
    cat = classify(prompt, text)
    out = {"category": cat, "priority": priority(text, model == "primary", cat), "employee_email": email_in(text)}
    if fault == "bad_enum":
        out["category"] = out["category"].title() + " Request"
    elif fault == "bad_email":
        out["employee_email"] = out["employee_email"].replace("@", ".x@", 1) if out["employee_email"] else "unknown@acme.test"
    body = json.dumps(out)
    if fault == "prose":
        body = "Sure! Here is the ticket you asked for:\n```json\n" + body + "\n```\nLet me know if you need anything else."
    elif fault == "truncated":
        body = body[: len(body) // 2]
    tokens_out = len(body) // 4
    latency = int(cfg["latency"] * (0.8 + 0.4 * _h("lat", model, key, attempt)))
    cost = (tokens_in * cfg["price_in"] + tokens_out * cfg["price_out"]) / 1e6
    return {"text": body, "fault": fault, "latency_ms": latency, "tokens_in": tokens_in, "tokens_out": tokens_out, "cost": cost}
