"""The live path: redact, ask the model through the shared gateway, check what comes back."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .guard import PRICES, check_output, redact

TIMEOUT = 40
FALLBACK = "I can help with prices, coupons and refills. For anything about doses or side effects, please ask a pharmacist."


def _system() -> str:
    table = "; ".join(f"{d} at {p}: ${v:.2f}" for (d, p), v in PRICES.items())
    return (
        "You answer questions in a prescription savings app. At most two short sentences. "
        f"Never advise on doses. Quote only these prices: {table}."
    )


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(
            {"messages": [{"role": "system", "content": _system()}, {"role": "user", "content": prompt}], "max_tokens": 70}
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def ask(text: str, visitor: str = "") -> dict:
    safe, found = redact(text)
    out = {"model_saw": safe, "redacted": found, "raw_reply": "", "caught": [], "reply": FALLBACK}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return out | {"label": "no model configured: built-in answer"}
    try:
        reply, tier, label = _gateway(safe, visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return out | {"label": "model unreachable: built-in answer"}
    if tier == "offline" or not reply:
        return out | {"label": "model busy: built-in answer"}
    caught = check_output(reply)
    return out | {"raw_reply": reply, "caught": caught, "reply": FALLBACK if caught else reply, "label": label or tier}
