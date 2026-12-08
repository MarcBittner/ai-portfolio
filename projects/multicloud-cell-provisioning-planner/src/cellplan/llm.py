"""Plain-language explanations through the shared LLM gateway, with a deterministic template.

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

SYSTEM = ("You are a platform engineer writing a short note for the on-call channel about an infrastructure change. In at most two short "
          "sentences, in plain words, say what the problem or plan is and what the fix or next step is. "
          "Use only the facts given. Do not add numbers that are not in the facts.")
TIMEOUT = 40
BUSY_RETRIES = 2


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


def finding_facts(f: dict) -> tuple[str, str]:
    facts = f"Problem: {f['title']}. Cells: {', '.join(f['cells'])}. Detail: {f['evidence'][0]['text']}. Fix: {f['fix']['summary']}."
    template = f"{f['title']}. {f['evidence'][0]['text']}. Proposed: {f['fix']['summary']}."
    return facts, template


def plan_facts(rev: dict) -> tuple[str, str]:
    req, prop = rev["requested"]["waves"], rev["proposed"]["waves"]
    big = max((w["traffic"] for w in req), default=0)
    pbig = max((w["traffic"] for w in prop), default=0)
    n = len(rev["findings"])
    facts = (f"Change set {rev['title']}. {len(rev['cells'])} of {rev['fleet_cells']} cells change, {sum(len(c['ops']) for c in rev['cells'])} operations. "
             f"Requested rollout: {len(req)} waves, largest {big}% of traffic. {n} findings. "
             f"Proposed rollout: {len(prop)} waves, largest {pbig}% of traffic, {len(rev['proposed']['findings_left'])} findings left. Approval is required before apply.")
    template = (f"{len(rev['cells'])} of {rev['fleet_cells']} cells change. The requested rollout has {len(req)} waves with up to {big}% of traffic in one; "
                f"{n} safety finding(s) were raised. The proposed rollout has {len(prop)} waves, largest {pbig}% of traffic, and still needs approval before apply.")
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
