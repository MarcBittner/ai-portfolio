"""One real model call for the generate step, through the shared LLM gateway."""

import json
import os
import time
import urllib.error
import urllib.request

SYSTEM = "Answer from the runbook text only, in one short sentence."


def generate(question: str, context: str, visitor: str = "") -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    body = {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Runbooks:\n{context}\n\nQuestion: {question}"},
        ],
        "max_tokens": 60,
    }
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=45) as r:  # noqa: S310
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        label = (
            "Gateway allowance used up; try again later."
            if e.code == 429
            else f"Gateway returned HTTP {e.code}."
        )
        return {"tier": "unavailable", "label": label, "text": ""}
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError):
        return {"tier": "unavailable", "label": "Gateway unreachable.", "text": ""}
    return {
        "tier": d.get("x_tier", "unknown"),
        "label": d.get("x_label", ""),
        "text": text,
        "cached": bool(d.get("x_cached")),
        "ms": round((time.monotonic() - start) * 1000),
    }
