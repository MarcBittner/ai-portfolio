"""Customer-facing explanations through the shared LLM gateway, with a deterministic template.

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

SYSTEM = ("You are a field engineer explaining an infrastructure access rollout to a customer. In at most two short "
          "sentences, in plain words, say what is wrong or what the plan does and what the change does. "
          "Use only the facts given. Do not add numbers that are not in the facts.")
MAX_TOKENS = 70
TIMEOUT = 40


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def diagnosis_facts(customer: str, d: dict, failed: int, total: int) -> tuple[str, str]:
    refs = ", ".join(sorted(set(d["refs"]))) or "none"
    facts = (f"Customer {customer}. Problem: {d['title']}. Effect: {d['impact']} Where: {refs}. "
             f"{failed} of {total} recorded access samples fail. Fix: {d['fix']['summary']}.")
    template = (f"{d['title']}. {d['impact']} It shows at {refs}; {failed} of {total} recorded access samples fail. "
                f"The fix replaces the setting with the generated value and was re-checked against every sample.")
    return facts, template


def plan_facts(plan: dict) -> tuple[str, str]:
    c = plan["counts"]
    facts = (f"Customer {plan['customer']}. Identity provider {plan['idp']}. {c['resources']} resources, {c['ssh_nodes']} SSH nodes, "
             f"{c['roles']} roles, {c['machines']} machine identities, {c['static_credentials']} static credentials to retire, "
             f"{len(plan['risks'])} risks, {len(plan['phases'])} phases.")
    template = (f"The rollout covers {c['resources']} resources and {c['ssh_nodes']} SSH nodes in {len(plan['phases'])} phases. "
                f"{c['roles']} roles and {c['machines']} machine identities get short-lived certificates, and "
                f"{c['static_credentials']} static credentials are retired at cutover. {len(plan['risks'])} risks are tracked with their sources.")
    return facts, template


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                           {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(),
            str(body.get("x_tier", "")), str(body.get("x_label", "")))


def explain(facts: str, template: str, visitor: str = "") -> Explanation:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(facts, visitor)
    except urllib.error.HTTPError as exc:
        return Explanation(template, "offline", f"gateway busy or limited (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(template, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Explanation(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
