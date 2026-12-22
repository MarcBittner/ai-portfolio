"""Generative side: a model turns a verified equation into a story problem, and code rejects
any wording that drops or invents a number."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from .items import Item

SYSTEM = ("Rewrite the equation as a two-sentence story problem for an adult algebra learner. "
          "Use every number in the equation, add no other numbers, write digits, and never state the answer.")


def check(text: str, equation: str) -> str | None:
    want = sorted(re.findall(r"\d+", equation))
    got = sorted(re.findall(r"\d+", text))
    if not text.strip():
        return "empty reply"
    if set(want) - set(got):
        return "dropped a number from the equation"
    if set(got) - set(want):
        return "added a number that is not in the equation"
    if len(text) > 420:
        return "too long"
    return None


def gateway(equation: str) -> tuple[str, str, int] | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    body = json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": equation}],
                       "max_tokens": 90}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": "ship-gate"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read())
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            return None
        text = d["choices"][0]["message"]["content"].strip()
        tokens = (d.get("usage") or {}).get("total_tokens") or (len(SYSTEM) + len(equation) + len(text)) // 4
        return text, tier, int(tokens)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError, KeyError, IndexError):
        return None


def write(item: Item, complete=gateway) -> dict:
    t0 = time.perf_counter()
    got = complete(item.equation)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    fallback = f"Solve for x: {item.equation}"
    if got is None:
        return {"equation": item.equation, "text": fallback, "source": "fallback", "note": "no model answered", "tier": "", "tokens": 0, "ms": ms}
    text, tier, tokens = got
    why = check(text, item.equation)
    if why:
        return {"equation": item.equation, "text": fallback, "source": "fallback", "note": f"model reply rejected: {why}",
                "rejected": text, "tier": tier, "tokens": tokens, "ms": ms}
    return {"equation": item.equation, "text": text, "source": "model", "note": "", "tier": tier, "tokens": tokens, "ms": ms}
