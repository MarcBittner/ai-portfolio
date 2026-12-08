"""Narration through the shared gateway. The model only rephrases facts the code computed."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("Rewrite the facts as one or two plain sentences for a business user. Keep the facts in the same "
          "order and every figure exactly as written. Do not reinterpret, add numbers, names or advice.")


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def narrate(facts: str, visitor: str = "") -> dict:
    base = gateway_url()
    offline = {"text": facts, "tier": "offline", "label": "no model configured; showing the computed facts",
               "verified": True}
    if not base or not facts:
        return offline
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": "Facts: " + facts}],
                         "max_tokens": 90}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "90"))) as r:  # noqa: S310
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        why = "visitor limit reached; try later" if e.code == 429 else f"gateway error {e.code}"
        return {**offline, "label": why}
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return {**offline, "label": "gateway unreachable; showing the computed facts"}
    tier = d.get("x_tier", "unknown")
    label = d.get("x_label") or tier
    if not _numbers(text) <= _numbers(facts):
        return {"text": facts, "tier": tier, "label": f"{label} answered but invented a figure; "
                "its text was discarded and the computed facts are shown", "verified": False}
    return {"text": text, "tier": tier, "label": label, "verified": True}
