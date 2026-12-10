"""Plain-language note on a failed control. The reply is shown only if it states no number absent from the facts."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a platform security engineer writing to a hardware engineer who owns this "
          "cloud resource. In at most two short plain sentences say what could go wrong and what "
          "to change. Use only the facts given. Do not add numbers that are not in the facts.")
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def template(title: str, address: str, expected: str, observed: dict) -> str:
    seen = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(observed.items()))
    return f"{address} fails '{title}': found {seen}. Expected: {expected}."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts_text: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts_text)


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


def explain(title: str, address: str, expected: str, observed: dict, visitor: str = "") -> Explanation:
    fallback = template(title, address, expected, observed)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts = f"control: {title}; resource: {address}; expected: {expected}; observed: {json.dumps(observed, sort_keys=True)}"[:900]
    try:
        text, tier, label = _gateway(facts, visitor)
    except urllib.error.HTTPError as err:
        why = "shared free model is busy, try again shortly" if err.code == 429 else f"gateway error {err.code}"
        return Explanation(fallback, "offline", f"{why}: deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
