"""Stakeholder explanation through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number
it states appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

AUDIENCES = {
    "security": "a security lead who cares about blast radius and what an attacker could still reach",
    "executive": "a non-technical executive who wants to know whether to go ahead and what the risk is",
    "operations": "an IT operations lead who has to run the rollout and wants to know what could break",
}
MAX_TOKENS = 90
TIMEOUT = 100


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def system_for(audience: str) -> str:
    return (f"You write for {AUDIENCES[audience]}. In at most three short sentences, explain the access rollout result "
            "and the recommended decision. Use only the facts given. Do not add numbers that are not in the facts.")


def facts_text(f: dict) -> str:
    return json.dumps(f, sort_keys=True)


def template(f: dict, audience: str) -> str:
    gaps = f["unmet"]
    gap = f"Open gaps: {', '.join(gaps)}." if gaps else "No open gaps."
    lead = {"security": f"Reachable resource pairs drop from {f['reach_before']} to {f['reach_after']} ({f['reduction_pct']}% less).",
            "executive": f"{f['customer']}: {f['users']} people, {f['resources']} systems, decision: {f['decision']}.",
            "operations": f"{f['preserved_pct']}% of observed sessions keep working on day one."}[audience]
    return f"{lead} {gap} Decision: {f['decision']}."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def _gateway(system: str, prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def prompt_for(f: dict) -> str:
    return f"Facts: {facts_text(f)}"


def explain(f: dict, audience: str, visitor: str = "") -> Explanation:
    fallback = template(f, audience)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(fallback, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(system_for(audience), prompt_for(f), visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts_text(f)):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
