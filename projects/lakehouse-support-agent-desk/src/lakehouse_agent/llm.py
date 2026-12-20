"""Model-drafted handoff note via the shared gateway. Metrics, alerts and the gate never depend on it."""

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = "You are the AI engineer who owns a support-desk agent. In two short sentences tell the support lead what the evaluation shows and what to do next, using only the facts given."


def on_topic(text: str, reference: str) -> bool:
    ref = set(re.findall(r"[a-z0-9]{4,}", reference.lower()))
    return len(ref & set(re.findall(r"[a-z0-9]{4,}", text.lower()))) >= 3


def draft_note(facts: str, visitor: str = "") -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": facts}], "max_tokens": 110}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"tier": "rate_limited", "label": "Gateway allowance used up; try again later.", "text": ""}
        return {"tier": "error", "label": f"Gateway returned HTTP {e.code}.", "text": ""}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {"tier": "error", "label": "Gateway unreachable.", "text": ""}
    return {"tier": d.get("x_tier", "unknown"), "label": d.get("x_label", ""), "text": d["choices"][0]["message"]["content"].strip()}
