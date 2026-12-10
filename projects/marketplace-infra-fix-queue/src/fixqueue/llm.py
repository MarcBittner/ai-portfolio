"""Model-written wording through the shared LLM gateway, with a deterministic template.

The reply is shown only if every number in it appears in the facts it was given.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass

PLAN_SYSTEM = ("You are the infrastructure lead of a home exchange marketplace. In two short sentences tell the "
               "engineering team what to fix first and why. Use only the facts given. Do not add numbers.")
FIX_SYSTEM = ("You are an infrastructure lead. In two short sentences explain this tradeoff to a product engineer. "
              "Use only the facts given. Do not add numbers.")
TIMEOUT = 60
BUSY_RETRIES = 2


@dataclass
class Wording:
    text: str
    tier: str
    label: str

    def json(self) -> dict:
        return asdict(self)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", text)))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and _numbers(reply) <= _numbers(facts)


def _gateway(system: str, facts: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": facts}], "max_tokens": 60}
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                out = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == BUSY_RETRIES:
                raise
            time.sleep(10)
    return (out["choices"][0]["message"]["content"].strip(), str(out.get("x_tier", "")), str(out.get("x_label", "")))


def _ask(system: str, facts: str, template: str, visitor: str) -> Wording:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Wording(template, "offline", "built-in text (no model configured)")
    try:
        text, tier, label = _gateway(system, facts, visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Wording(template, "offline", "model busy or unreachable: built-in text shown")
    if tier == "offline" or not text:
        return Wording(template, "offline", label or "model offline: built-in text shown")
    if text[-1] not in ".!?":  # cut off at max_tokens
        text = text[: max(text.rfind(c) for c in ".!?") + 1]
    if not grounded(text, facts):
        return Wording(template, tier, f"{label}: reply rejected by the number check, built-in text shown")
    return Wording(text, tier, f"written by {label or tier}; number check passed")


def plan_note(plan: list[dict], season: str, visitor: str = "") -> Wording:
    facts = f"{season}. " + " ".join(f"Then: {f['title']}. {f['evidence']}" for f in plan[:3])
    template = (f"{season}: start with \"{plan[0]['title']}\". {plan[0]['evidence']} "
                + ("After that: " + "; ".join(f["title"].lower() for f in plan[1:]) + "." if len(plan) > 1 else ""))
    return _ask(PLAN_SYSTEM, facts, template.strip(), visitor)


def tradeoff_note(fix: dict, visitor: str = "") -> Wording:
    facts = f"Change: {fix['title']}. Today: {fix['evidence']} Tradeoff: {fix['tradeoff']}"
    return _ask(FIX_SYSTEM, facts, f"{fix['evidence']} {fix['tradeoff']}", visitor)
