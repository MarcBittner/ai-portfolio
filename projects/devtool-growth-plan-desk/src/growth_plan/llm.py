"""Model-drafted summary of the 30-day plan via the shared gateway. Verdicts and the plan never depend on it."""

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = (
    "You are a growth lead at a developer-security company. In three short sentences tell the founders "
    "where to put effort in the first 30 days, using only the facts given."
)


def on_topic(text: str, reference: str) -> bool:
    ref = set(re.findall(r"[a-z0-9]{4,}", reference.lower()))
    return len(ref & set(re.findall(r"[a-z0-9]{4,}", text.lower()))) >= 3


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def draft_summary(facts: str, visitor: str = "") -> dict:
    url = gateway_url()
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": facts}],
                         "max_tokens": 90}).encode(),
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
    return {"tier": d.get("x_tier", "unknown"), "label": d.get("x_label", ""),
            "text": d["choices"][0]["message"]["content"].strip()}
