"""Rationale wording through the shared LLM gateway, with a deterministic fallback.

The model phrases facts that code already computed. Its reply is accepted only if every
number it states appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = (
    "You are a staff engineer writing a decision rationale. In at most two short sentences explain "
    "the trade-off for the team. Use only the facts given. Do not add numbers that are not in the facts."
)
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Rationale:
    text: str
    tier: str
    label: str
    grounded: bool


def facts_text(result: dict) -> str:
    d = result["decision"]
    top = result["ranking"][0]
    p = result["plan"]
    return (
        f"Verdict {d['verdict']} for {d['chosen']} scoring {d['chosen_total']}; top ranked is {top['option']} scoring {top['total']}; "
        f"{len(d['conditions'])} blocking conditions; {p['days_needed']} days of work against {p['days_available']} available."
    )


def template(result: dict) -> str:
    return facts_text(result)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(
            {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": MAX_TOKENS}
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def explain(result: dict, visitor: str = "") -> Rationale:
    facts = facts_text(result)
    fallback = template(result)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Rationale(fallback, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(f"Facts: {facts}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Rationale(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Rationale(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Rationale(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Rationale(text, tier, label, True)
