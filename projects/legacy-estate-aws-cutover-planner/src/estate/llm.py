"""Model calls through the shared LLM gateway. Code decides, the model reads and narrates:
classification answers must be in the allowed target set; narrated numbers must come from the facts."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass

from .classify import TARGETS
from .model import Host

TIMEOUT = 45
CLASSIFY_SYSTEM = ("You place a legacy server on one AWS service. Answer with exactly one word from: "
                   + ", ".join(TARGETS) + ". If unsure answer manual-review.")
SUMMARY_SYSTEM = ("You are a DevOps lead writing two short sentences for a customer about a cloud migration "
                  "plan. Use only the facts given. Do not add numbers that are not in the facts.")


@dataclass
class Narration:
    text: str
    tier: str
    label: str
    grounded: bool


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def _call(system: str, user: str, max_tokens: int, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def classifier(visitor: str = ""):
    if not enabled():
        return None

    def ask(h: Host) -> tuple[str, str, str]:
        return _call(CLASSIFY_SYSTEM, f"os: {h.os}; ports: {h.ports}; notes: {h.notes}", 8, visitor)
    return ask


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def summary_facts(plan: dict) -> str:
    c = plan["counts"]
    parts = ", ".join(f"{n} {t}" for t, n in sorted(c.items()))
    return (f"{plan['hosts']} hosts move in {len(plan['waves'])} waves; targets: {parts}; "
            f"{plan['manual']} need a person; largest data copy takes about {plan['max_copy_hours']} hours")


def template(plan: dict) -> str:
    return summary_facts(plan) + (". Each wave is provisioned from Terraform, verified by health checks, "
                                   "and can be rolled back by DNS.")


def narrate(plan: dict, visitor: str = "") -> Narration:
    fallback = template(plan)
    if not enabled():
        return Narration(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts = summary_facts(plan)
    try:
        text, tier, label = _call(SUMMARY_SYSTEM, facts, 70, visitor)
    except Exception as exc:  # any gateway failure ends in the template
        return Narration(fallback, "offline", f"gateway unreachable ({type(exc).__name__}): deterministic template", True)
    if tier == "offline" or not text:
        return Narration(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Narration(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Narration(text, tier, label, True)
