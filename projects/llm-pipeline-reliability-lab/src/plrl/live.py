"""Spot check through the shared gateway; the answer goes through the same parser and validator as the offline models."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from . import pipeline as P

SYSTEM = (
    "You triage IT requests. Reply with one JSON object only: "
    '{"category": one of access|hardware|software|security|onboarding|offboarding, "priority": p1|p2|p3, "employee_email": the email of the person the request is about}. '
    "Category hints:\n"
)


def spot_check(prompt: str, text: str, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"served": False, "label": "no gateway configured"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM + prompt}, {"role": "user", "content": text}], "max_tokens": 80, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "90"))) as r:  # noqa: S310
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"served": False, "label": "visitor limit reached" if e.code == 429 else f"gateway error {e.code}"}
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return {"served": False, "label": "gateway unreachable"}
    raw = d["choices"][0]["message"]["content"].strip()
    cfg = P.PRESETS["resilient"]
    obj, note = P.parse(raw, cfg)
    err = note if obj is None else P.check(obj, cfg)
    return {"served": True, "label": d.get("x_label") or d.get("x_tier", "unknown"), "raw": raw[:400], "ticket": None if err else obj, "rejected": err, "note": note}
