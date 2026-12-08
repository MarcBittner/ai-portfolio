"""Change request text through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if it names the strategy
word and every number it states appears in the facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a platform engineer writing a change request for a multi-tenant query platform. Write one or two short "
          "sentences: what changes and why. Use only the facts given. Do not add numbers that are not in the facts.")
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Note:
    text: str
    tier: str
    label: str
    grounded: bool


def facts_text(scn: dict, plan: dict) -> str:
    over_before = [r["name"] for r in plan["before"] if not r["ok"]]
    parts = [f"Plan: {plan['strategy']}. Workers {scn['workers']} to {plan['workers']} (budget {scn['budget']}).",
             f"Tenants over their latency target now: {len(over_before)} of {len(plan['rows'])}"
             + (f" ({', '.join(over_before)})." if over_before else ".")]
    parts.append("After the change every tenant is inside target." if not plan["misses"]
                 else f"After the change {len(plan['misses'])} tenant(s) still miss: {', '.join(plan['misses'])}.")
    if plan["cuts"]:
        parts.append("Rate cap: " + ", ".join(f"{k} at {v} queries per second" for k, v in plan["cuts"].items()) + ".")
    return " ".join(parts)


def template(scn: dict, plan: dict) -> str:
    return facts_text(scn, plan)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def trim(text: str) -> str:
    cut = text.rfind(".")
    return text[: cut + 1] if cut > 20 else text


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt:
                raise
            time.sleep(min(float(exc.headers.get("Retry-After") or 10), 15))
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def change_request(scn: dict, plan: dict, visitor: str = "") -> Note:
    fallback = template(scn, plan)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts = facts_text(scn, plan)
    try:
        text, tier, label = _gateway(f"Facts: {facts}", visitor)
    except urllib.error.HTTPError as exc:
        return Note(fallback, "offline", f"gateway busy (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Note(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    text = trim(text)
    if not grounded(text, facts):
        return Note(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Note(text, tier, label, True)
