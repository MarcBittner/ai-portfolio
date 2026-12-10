"""A model drafts the post-incident note. It is shown only if it adds no number and suggests nothing that weakens the check."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a senior site reliability engineer. In at most two short plain sentences tell the next on-call engineer "
          "what went wrong and what to do first. Use only the facts given. Do not add numbers.")
MAX_TOKENS = 70
TIMEOUT = 40
WEAKENING = re.compile(r"\b(disable|disabling|ignore|ignoring|skip|skipping|suppress|silence the|mute|turn off|raise the threshold|"
                       r"increase the threshold|lower the objective|mark (it|this) as pass)", re.I)


@dataclass
class Note:
    text: str
    tier: str
    label: str
    used_model: bool


def template(name: str, title: str, problems: list[str], steps: list[str]) -> str:
    first = steps[0] if steps else "Re-run the check and confirm the cause before closing it."
    return f"{name}, {title.lower()}: {'; '.join(problems)}. Next: {first}"


def rejection(reply: str, facts: str) -> str | None:
    if not reply.strip() or len(reply) > 600:
        return "empty or too long"
    if not set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts)):
        return "stated a number that is not in the evidence"
    if WEAKENING.search(reply):
        return "suggested weakening the check"
    return None


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def draft(name: str, title: str, problems: list[str], steps: list[str], visitor: str = "") -> Note:
    fallback = template(name, title, problems, steps)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(fallback, "offline", "No model configured: note written by code", False)
    facts = f"environment: {name}; check: {title}; found: {'; '.join(problems)}; runbook: {' '.join(steps)}"[:900]
    try:
        text, tier, label = _gateway(facts, visitor)
    except urllib.error.HTTPError as err:
        why = "Shared free model is busy" if err.code == 429 else f"Model gateway error {err.code}"
        return Note(fallback, "offline", f"{why}: note written by code", False)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(fallback, "offline", "Model unreachable: note written by code", False)
    if tier == "offline" or not text:
        return Note(fallback, "offline", f"{label or 'No model answered'}: note written by code", False)
    why = rejection(text, facts)
    if why:
        return Note(fallback, tier, f"{label}: model draft rejected ({why}), note written by code", False)
    return Note(text, tier, label, True)
