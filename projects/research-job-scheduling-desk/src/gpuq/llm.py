"""Calls to the shared LLM gateway. Every caller has a rule-based answer to fall back on."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

BUDGET = 45  # total seconds before the rules answer instead
RETRY_AFTER = 8


def chat(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    """Returns (text, tier, label); tier "offline" with empty text when no model answered."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return "", "offline", "no gateway configured: rules answered"
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    deadline = time.monotonic() + BUDGET
    try:
        while True:
            try:
                with urllib.request.urlopen(req, timeout=max(1.0, deadline - time.monotonic())) as resp:  # noqa: S310
                    body = json.loads(resp.read())
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 429 or time.monotonic() + RETRY_AFTER >= deadline:
                    raise
                time.sleep(RETRY_AFTER)
        text = body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return "", "offline", "gateway unreachable or busy: rules answered"
    tier = str(body.get("x_tier", ""))
    label = str(body.get("x_label", "")) or tier
    if tier == "offline" or not text:
        return "", "offline", label or "gateway offline tier: rules answered"
    return text, tier, label


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def grounded(reply: str, facts: str) -> bool:
    return bool(reply) and len(reply) <= 800 and numbers(reply) <= numbers(facts)


UPDATE_SYSTEM = ("You are an infrastructure software manager. In two short sentences tell leadership which project "
                 "the team ships first and the main tradeoff. Use only the facts. Do not add numbers.")


def update_facts(rm: dict) -> str:
    top, second = rm["projects"][0], rm["projects"][1]
    biggest = max(rm["projects"], key=lambda p: p["dollars_per_week"])
    worst = min(rm["projects"], key=lambda p: p["dollars_per_week"])
    return (f"Ship first: {top['name']}, {top['eng_weeks']} engineer-weeks, recovers ${top['dollars_per_week']} a week. "
            f"Next: {second['name']}. Largest total gain: {biggest['name']} at ${biggest['dollars_per_week']} a week but "
            f"{biggest['eng_weeks']} engineer-weeks. Do not ship yet: {worst['name']}, "
            f"worst-case wait goes to {worst['p95_wait']} hours.")


def update_template(rm: dict) -> str:
    top, second = rm["projects"][0], rm["projects"][1]
    worst = min(rm["projects"], key=lambda p: p["dollars_per_week"])
    return (f"Ship {top['name'].lower()} first: {top['eng_weeks']} engineer-weeks for about ${top['dollars_per_week']} of "
            f"recovered compute a week, then {second['name'].lower()}. Hold {worst['name'].lower()}: it trades "
            f"throughput for fairness, which is a policy decision, not a quick win.")


def leadership_update(rm: dict, visitor: str) -> dict:
    facts = update_facts(rm)
    text, tier, label = chat(UPDATE_SYSTEM, f"Facts: {facts}", visitor, 90)
    if not text:
        return {"text": update_template(rm), "tier": tier, "label": label, "facts": facts}
    text = text if text.endswith((".", "!", "?")) else text.rsplit(".", 1)[0] + "."
    top = rm["projects"][0]["name"].lower()
    if not grounded(text, facts) or top not in text.lower():
        why = "a number not in the facts" if not grounded(text, facts) else "a different first project"
        return {"text": update_template(rm), "tier": tier, "label": f"{label}: reply rejected ({why}), template shown",
                "facts": facts}
    return {"text": text, "tier": tier, "label": label, "facts": facts}
