"""Asks a model for a second reading of the slow trace. Code checks it; the model never decides."""

from __future__ import annotations

import json
import re

from . import attribute, llm

SYSTEM = ("You are an on-call platform engineer for an ad decision service. From the trace summary choose why the request is slow. "
          'Reply with JSON only: {"cause": "<one of cache_miss, bidder_wait, rule_scan, cpu_throttle>"}')


def summary(trace: dict) -> str:
    groups: dict[str, list[float]] = {}
    for s in trace["spans"]:
        groups.setdefault(s["name"], []).append(s["ms"])
    lines = [f"{name}: ran {len(ms)} time(s), {sum(ms):.0f} ms in total" for name, ms in groups.items()]
    meanings = [f"{k} = {v}" for k, v in attribute.CAUSES.items()]
    return "\n".join([f"Request took {trace['ms']:.0f} ms.", *lines, "Causes:", *meanings])


def parse(text: str) -> str | None:
    match = re.search(r"\{.*?\}", text, re.S)
    if not match:
        return None
    try:
        cause = json.loads(match.group(0)).get("cause")
    except (ValueError, AttributeError):
        return None
    return cause if isinstance(cause, str) and cause in attribute.CAUSES else None


def investigate(trace: dict, found: dict, visitor: str = "") -> dict:
    try:
        answer = llm.chat(SYSTEM, summary(trace), visitor=visitor, max_tokens=30)
    except llm.LLMUnavailable as exc:
        return {"answered": False, "note": f"No model answer ({exc}). The result above comes from code and does not need one."}
    cause = parse(answer.text)
    if cause is None:
        note = "The model's reply was not one of the four causes, so it is ignored."
    elif cause == found["cause"]:
        note = f"The model agrees with the trace: {attribute.CAUSES[cause]}."
    else:
        note = f"The model said \"{attribute.CAUSES[cause]}\". The span timings do not support that, so it is ignored."
    return {"answered": True, "agrees": cause == found["cause"], "cause": cause, "note": note, "tier": answer.tier, "model": answer.label}
