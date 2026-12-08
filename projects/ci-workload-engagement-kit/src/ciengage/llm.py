"""Scope statement through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states
appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

AUDIENCES = {
    "executive": "a customer executive who will sign the engagement and wants the outcome, the cost and the date",
    "platform": "the customer's platform lead who has to live with the change and wants to know what is touched",
    "handoff": "the product and engineering team who will take the work over and want to know what is generic and what is not",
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
    return (f"You write for {AUDIENCES[audience]}. In at most three short sentences, write the scope statement of the engagement "
            "and the recommended decision. Use only the facts given. Do not add numbers that are not in the facts.")


def facts_text(f: dict) -> str:
    return json.dumps(f, sort_keys=True)


def template(f: dict, audience: str) -> str:
    gaps = f["open"]
    gap = f"Open before work starts: {', '.join(gaps)}." if gaps else "Nothing is open."
    if f["decision"] == "decline":
        return f"{f['customer']}: no engagement. The run history shows no measurable gap, so there is nothing to build that moves a number. {len(f['routed'])} asks go elsewhere."
    lead = {"executive": f"{f['customer']}: about {f['hours']} hours over {f['weeks']} week(s) takes p95 build time from {f['p95_before']} to {f['p95_after']} minutes "
                         f"and monthly compute from ${f['cost_before']} to ${f['cost_after']}.",
            "platform": f"{f['customer']}: queue ceilings and step sharding change; p95 build time drops from {f['p95_before']} to {f['p95_after']} minutes "
                        f"and queue wait to {f['wait_after']} seconds.",
            "handoff": f"{f['customer']}: {f['product_gaps']} ask(s) are seen at other customers and go to Product; {f['change_requests']} are priced as added scope."}[audience]
    return f"{lead} {gap} Decision: {f['decision'].replace('_', ' ')}."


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
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Explanation(fallback, "offline", f"gateway {why}: deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts_text(f)):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
