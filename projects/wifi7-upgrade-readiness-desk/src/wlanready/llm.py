"""The model writes the customer summary. Code rejects a reply that states a number the plan did not produce."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You are a pre-sales network engineer. In at most three short plain sentences, tell the customer whether the upgrade works on their "
          "current switches, what must change and why. Name every switch that must change. Use only the facts given. Add no numbers that are not in the facts.")


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and numbers(reply) <= numbers(facts)


def contradicts(text: str, changed: list[str]) -> bool:
    """True when switches must change and the reply omits one of them or says the current ones are enough."""
    if not changed:
        return False
    low = text.lower()
    if any(name.lower() not in low for name in changed):
        return True
    return bool(re.search(r"(?<!not )(?<!n't )\b(works?|passes|pass|sufficient|enough)\b[^.;]{0,40}\b(current|existing)\b", low))


def summarize(facts: str, template: str, visitor: str = "", changed: list[str] | None = None) -> dict:
    def fallback(label: str) -> dict:
        return {"text": template, "source": "template", "label": label}

    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return fallback("No model is configured, so this is the template built from the plan.")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "Facts:\n" + facts}], "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError, AttributeError, OSError):
        return fallback("The model did not answer, so this is the template built from the plan.")
    if body.get("x_tier") == "offline" or not text:
        return fallback("No model was available, so this is the template built from the plan.")
    if not grounded(text, facts):
        return fallback("The model stated a number the plan does not contain, so its reply was dropped and the template is shown.")
    if contradicts(text, changed or []):
        return fallback("The model's reply disagreed with the switch check, so it was dropped and the template is shown.")
    return {"text": text, "source": "model",
            "label": f"Written by {body.get('x_label') or 'a language model'}. Numbers and switch names checked against the plan."}
