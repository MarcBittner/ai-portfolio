"""The client handoff note through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states
appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a DevOps consultant writing the opening lines of a handoff note to a small-business client. In at most three short sentences, "
          "in plain words, say what was set up, what it costs per month, and the one thing to watch. Use only the facts given. Do not add numbers that are not in the facts.")
TIMEOUT = 60
BUSY_RETRIES = 2


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def _numbers(text: str) -> set[float]:
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def grounded(reply: str, facts: str) -> bool:
    """Every number in the reply is a number in the facts, or a whole-number rounding of one."""
    allowed = _numbers(facts)
    allowed |= {float(round(x)) for x in allowed}
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= allowed


def handoff_facts(rev: dict) -> tuple[str, str]:
    p = rev["proposed"]
    c = p["cost"]
    names = " and ".join(f"{x['service']} on {x['cloud'].upper()}" for x in c["per_cloud"])
    n_fix = len(rev["applied"])
    left = len(rev["left_ids"])
    facts = (f"Service {rev['name']} runs on {names}. Estimated cost ${c['monthly']} a month against a budget of ${c['budget']}. "
             f"Modelled uptime {c['availability']}% against a target of {c['slo']}%. {n_fix} problems in the first draft were fixed; {left} left for a human to decide.")
    template = (f"{rev['name']} runs on {names}. Estimated cost is ${c['monthly']} a month against a ${c['budget']} budget, with modelled uptime of "
                f"{c['availability']}% against a {c['slo']}% target. {n_fix} problems in the first draft were fixed; {left} left for a human to decide.")
    return facts, template


def _gateway(prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


def explain(facts: str, template: str, visitor: str = "", max_tokens: int = 70) -> Explanation:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        for attempt in range(BUSY_RETRIES):
            try:
                text, tier, label = _gateway(facts, visitor, max_tokens)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < BUSY_RETRIES - 1 and _retryable(exc):
                    time.sleep(min(int(exc.headers.get("retry-after") or 10), 12))
                    continue
                raise
    except urllib.error.HTTPError as exc:
        return Explanation(template, "offline", f"gateway busy or limited (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(template, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Explanation(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
