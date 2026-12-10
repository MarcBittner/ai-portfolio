"""Optional model router through the shared LLM gateway. It returns one word; code validates it."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .core import AGENTS

SYSTEM = ("You route a borrower's message at a lender. Answer with exactly one word: application (their loan application or documents), "
          "payments (balance, due date, autopay), hardship (trouble paying, money problems, moving a date), person (anything else).")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def route_with_model(text: str, visitor: str = "") -> tuple[str | None, str]:
    if not enabled():
        return None, "no model configured"
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:300]}], "max_tokens": 6, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        words = re.findall(r"[a-z]+", body["choices"][0]["message"]["content"].lower())
    except Exception:
        return None, "model unavailable"
    label = str(body.get("x_label") or body.get("x_tier") or "model")
    if words and words[0] in AGENTS:
        return words[0], f"model: {label}"
    return None, f"model answer unusable: {label}"
