"""The model only proposes the extracted fields; extract.validate decides whether they are used."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .extract import LOSS, SYSTEMS

TIMEOUT = 110
SYSTEM = (
    "You read one plant-floor problem report and reply with one JSON object with keys loss, hours_per_week, systems, data_source_digital, scope. "
    "loss is one of: " + ", ".join(LOSS) + " or null. hours_per_week is hours lost per week as a number or null. "
    "systems is a list from: " + ", ".join(SYSTEMS) + ". data_source_digital is true or false. scope is single-process or whole-plant. Reply with the JSON only."
)


@dataclass
class Reply:
    fields: dict | None
    tier: str
    label: str


def _gateway(text: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}], "max_tokens": 80}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def fields_from_model(text: str, visitor: str = "") -> Reply:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Reply(None, "offline", "no gateway configured: rule-based reading used")
    try:
        out, tier, label = _gateway(text, visitor)
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply(None, "offline", f"gateway {why}: rule-based reading used")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply(None, "offline", "gateway unreachable: rule-based reading used")
    if tier == "offline" or not out:
        return Reply(None, "offline", label or "gateway offline tier: rule-based reading used")
    fields = parse_json(out)
    if fields is None:
        return Reply(None, tier, f"{label}: reply was not JSON, rule-based reading used")
    return Reply(fields, tier, label)
