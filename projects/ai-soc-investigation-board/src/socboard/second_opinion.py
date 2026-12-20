"""Asks a model for a second reading. If it disagrees with the agent the alert goes to a person; the model never closes anything."""

from __future__ import annotations

import json
import re

from . import llm

SYSTEM = ('You are a senior SOC analyst. From the evidence decide if the alert is a real threat. Reply with JSON only: {"verdict": "malicious"} or {"verdict": "benign"}')


def prompt(alert: dict, result: dict) -> str:
    steps = "\n".join(f"{s['tool']}: {s['found']}" for s in result["steps"])
    return f"Alert: {alert['title']}\n{steps}"


def parse(text: str) -> str | None:
    match = re.search(r"\{.*?\}", text, re.S)
    if not match:
        return None
    try:
        v = json.loads(match.group(0)).get("verdict")
    except (ValueError, AttributeError):
        return None
    return v if v in ("malicious", "benign") else None


def ask(alert: dict, result: dict, visitor: str = "") -> dict:
    try:
        answer = llm.chat(SYSTEM, prompt(alert, result), visitor=visitor, max_tokens=20)
    except llm.LLMUnavailable as exc:
        return {"answered": False, "note": f"No model answer ({exc}). The agent's determination stands on its own."}
    v = parse(answer.text)
    if v is None:
        return {"answered": True, "tier": answer.tier, "model": answer.label, "note": "The model's reply was not a verdict, so it is ignored."}
    agree = v == result["verdict"]
    note = "The model agrees with the agent." if agree else f"The model says {v}, the agent says {result['verdict']}. The alert is sent to an analyst."
    return {"answered": True, "agrees": agree, "verdict": v, "send_to_human": not agree, "tier": answer.tier, "model": answer.label, "note": note}
