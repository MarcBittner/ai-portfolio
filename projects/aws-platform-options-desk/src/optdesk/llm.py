"""Plain-words summary through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed; its reply is accepted only if every number it states is in those facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = (
    "You advise a principal architect. In at most three short sentences explain the recommendation to a "
    "non-technical sponsor. Use only the facts given. Do not add numbers that are not in the facts."
)
MAX_TOKENS = 90
TIMEOUT = 40


def template(result: dict) -> str:
    top = result["options"][0]
    s = f"Recommend {top['name']}: {top['total']} of 100, ahead by {result['margin']} points."
    out = [o["name"] for o in result["options"] if not o["eligible"]]
    if out:
        s += f" Excluded for failing a constraint: {', '.join(out)}."
    if result["flips"]:
        f = result["flips"][0]
        s += f" A {f['shift']}-point change in one weight would change the answer."
    else:
        s += " No weight change flips the ranking."
    return s


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and _numbers(reply) <= _numbers(facts)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def summarise(result: dict, visitor: str = "") -> dict:
    fallback = template(result)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    try:
        text, tier, label = _gateway(f"Facts: {fallback}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return {"text": fallback, "tier": "offline", "label": "gateway unreachable: deterministic template"}
    if tier == "offline" or not text:
        return {"text": fallback, "tier": "offline", "label": label or "gateway offline tier: deterministic template"}
    if not grounded(text, fallback):
        return {"text": fallback, "tier": tier, "label": f"{label}: reply rejected (stated a number not in the facts), template shown"}
    return {"text": text, "tier": tier, "label": label}
