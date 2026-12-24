"""The message a user sees. A model writes it; code rejects text that leaks values or drifts."""

import json
import os
import re
import urllib.error
import urllib.request

from .engine import BY_ID

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "25"))
OUTCOME = {"audit": "nothing is shown to you", "tip": "you can continue",
           "override": "you can still continue if you type why the business needs it", "block": "it was blocked"}
SYSTEM = (
    "You write the short pop-up an employee sees when a data protection rule fires. Plain friendly "
    "English, at most 45 words, no jargon, no accusation. Say what was noticed, what happens now and "
    "what to do instead. Do not quote any data value and do not add facts."
)


def template(policy_id: str, stage: str) -> str:
    p = BY_ID[policy_id]
    return (f"This looks like it contains {p['sit']}. For this action, {OUTCOME[stage]}. "
            f"Use the company-managed option, or ask the {p['owner']} for an exception.")


def valid(text: str, stage: str) -> bool:
    low = text.lower()
    if not text or len(text.split()) > 60 or re.search(r"\d[\d -]{4,}\d", text):
        return False
    says_blocked = "blocked" in low
    return says_blocked if stage == "block" else not says_blocked


def coach(policy_id: str, stage: str, visitor: str = "") -> dict:
    fallback = {"text": template(policy_id, stage), "source": "template"}
    if not GATEWAY:
        return {**fallback, "label": "Template text: no model gateway configured."}
    p = BY_ID[policy_id]
    prompt = f"Rule: {p['name']}. Data noticed: {p['sit']}. What happens now: {OUTCOME[stage]}. " \
             f"Who grants exceptions: {p['owner']}."
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}], "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            data = json.loads(resp.read().decode())
        if data.get("x_tier") == "offline":
            return {**fallback, "label": "Template text: the gateway answered from its offline tier."}
        text = (data["choices"][0]["message"]["content"] or "").strip().strip('"')
    except urllib.error.HTTPError as exc:
        why = "the shared model is busy or the allowance is used up" if exc.code == 429 else \
            f"gateway error {exc.code}"
        return {**fallback, "label": f"Template text: {why}."}
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return {**fallback, "label": "Template text: the model gateway did not answer."}
    if not valid(text, stage):
        return {**fallback, "label": "Template text: the model's wording failed the check."}
    name = data.get("x_label") or data.get("model") or "a model"
    return {"text": text, "source": "model", "label": f"Written by {name}, checked by code."}
