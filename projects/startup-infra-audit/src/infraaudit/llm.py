"""Model-written wording through the shared LLM gateway, with a deterministic template.

Code found the problem and wrote the fix. The model only phrases it, and its reply is shown
only if every number in it appears in the facts; otherwise the template is shown and says so.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a platform engineer answering a customer's security questionnaire. In at most two short "
          "sentences say why this finding would be flagged and what fixing it changes. Use only the facts "
          "given. Do not add numbers that are not in the facts.")
BRIEF_SYSTEM = ("You are a platform engineer writing two short sentences for the CEO: what to fix first this "
                "week and why. Use only the findings given. Do not add numbers that are not in the findings.")
TIMEOUT = 70
BUSY_RETRIES = 2


@dataclass
class Wording:
    text: str
    tier: str
    label: str
    grounded: bool


def finding_template(title: str, facts: dict, fixable: bool) -> str:
    detail = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(facts.items()))
    tail = "A tested automatic fix is ready." if fixable else "There is no safe automatic fix: change it by hand."
    return f"{title} ({detail}). {tail}"


def brief_template(top: list[dict]) -> str:
    names = "; ".join(f"{i}. {f['title']} in {f['file']}" for i, f in enumerate(top, 1))
    return f"Fix first: {names}. Each is a one-line change with a tested fix or a clear manual step."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts_text: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and _numbers(reply) <= _numbers(facts_text)


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system},
                                           {"role": "user", "content": prompt}],
                              "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == BUSY_RETRIES:
                raise
            wait = json.loads(exc.read() or b"{}").get("error", {}).get("retry_after", 10)
            time.sleep(min(float(wait), 15))
    return (body["choices"][0]["message"]["content"].strip(),
            str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _ask(system: str, prompt: str, facts_text: str, fallback: str, visitor: str, max_tokens: int) -> Wording:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Wording(fallback, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(system, prompt, visitor, max_tokens)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Wording(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Wording(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if text[-1] not in ".!?":  # cut off at max_tokens
        text = text[: max(text.rfind(c) for c in ".!?") + 1] or fallback
    if not grounded(text, facts_text):
        return Wording(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), "
                       "template shown", False)
    return Wording(text, tier, label, True)


def explain(finding: dict, visitor: str = "") -> Wording:
    facts_text = (f"{finding['title']}; meaning: {finding['meaning']}; file {finding['file']}; "
                  f"{json.dumps(finding['facts'], sort_keys=True)}; automatic fix: {'yes' if finding['fixable'] else 'no'}")
    return _ask(SYSTEM, f"Finding: {facts_text}", facts_text,
                finding_template(finding["title"], finding["facts"], finding["fixable"]), visitor, 60)


def brief(top: list[dict], visitor: str = "") -> Wording:
    facts_text = " | ".join(f"{i}. {f['title']} ({f['severity']}, {f['pillar']}) in {f['file']}"
                            for i, f in enumerate(top, 1))
    return _ask(BRIEF_SYSTEM, f"Top findings: {facts_text}", facts_text, brief_template(top), visitor, 160)
