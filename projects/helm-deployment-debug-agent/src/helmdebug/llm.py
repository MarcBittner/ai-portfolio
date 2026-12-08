"""Customer update and product case, written through the shared LLM gateway with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states appears in those facts;
otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

AUDIENCES = {
    "customer": "the customer's platform engineer, who wants to know what was wrong and what happens next",
    "product": "the product and engineering team, who need the case for a change in the chart or the product",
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
    return (f"You write for {AUDIENCES[audience]}. In at most three short sentences, explain the deployment diagnosis. "
            "Use only the facts given. Do not add numbers that are not in the facts.")


def facts_text(f: dict) -> str:
    return json.dumps(f, sort_keys=True)


def prompt_for(f: dict, audience: str = "customer") -> str:
    return f"Audience: {audience}. Facts: {facts_text(f)}"


def template(f: dict, audience: str) -> str:
    if audience == "product":
        if f["product_cases"]:
            return (f"{f['customer']} runs Kubernetes {f['kube']} and the chart renders an API that cluster does not have. "
                    "The workaround is to switch the feature off; the ask is a fallback API version in the chart.")
        return f"{f['customer']}: no product change needed, the {f['faults']} fault(s) were configuration."
    causes = ", ".join(f["causes"]) or "none"
    return (f"{f['customer']}, revision {f['revision']}: {f['faults']} fault(s) found ({causes}). The values patch fixes {f['patched']}; "
            f"{f['customer_actions']} need something from you. Status: {f['status']}.")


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


def explain(f: dict, audience: str, visitor: str = "") -> Explanation:
    fallback = template(f, audience)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(fallback, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(system_for(audience), prompt_for(f, audience), visitor)
    except urllib.error.HTTPError as exc:
        why = "gateway busy or over its allowance" if exc.code == 429 else f"gateway error {exc.code}"
        return Explanation(fallback, "offline", f"{why}: deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts_text(f)):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
