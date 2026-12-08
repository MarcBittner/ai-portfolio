"""Variant C: the same labelling job done by a model behind the shared gateway.

A reply counts only if it names exactly one of the allowed labels; anything else is scored wrong and
counted as unparseable, so a chatty or offline model cannot look better than it is.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MAX_TOKENS = 6
TIMEOUT = 45
CASES = 12


def system_prompt(labels: list[str]) -> str:
    return f"Label the message with exactly one of: {', '.join(labels)}. Reply with that one word only."


def parse(reply: str, labels: list[str]) -> str | None:
    found = {w for w in re.findall(r"[a-z]+", reply.lower()) if w in labels}
    return next(iter(found)) if len(found) == 1 else None


def _ask(system: str, text: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": text}],
                         "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"], str(body.get("x_tier", "")), str(body.get("x_label", "")))


def classify(cases: list[dict], labels: list[str], visitor: str = "") -> dict:
    """Returns {available, preds (None = no usable answer), tier, label, note}."""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"available": False, "preds": [], "tier": "none", "label": "", "note": "no gateway configured"}
    system = system_prompt(labels)

    def one(case: dict):
        try:
            return _ask(system, case["text"], visitor)
        except urllib.error.HTTPError as exc:
            return ("", f"http{exc.code}", "")
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            return ("", "unreachable", "")

    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = list(pool.map(one, cases))
    tiers = sorted({t for _, t, _ in replies if t})
    label = next((lb for _, _, lb in replies if lb), "")
    preds = [None if t in ("offline", "unreachable") or t.startswith("http") else parse(r, labels)
             for r, t, _ in replies]
    answered = sum(p is not None for p in preds)
    note = "" if answered == len(cases) else f"{len(cases) - answered} of {len(cases)} had no usable answer (scored wrong)"
    return {"available": True, "preds": preds, "tier": "/".join(tiers) or "none", "label": label, "note": note}
