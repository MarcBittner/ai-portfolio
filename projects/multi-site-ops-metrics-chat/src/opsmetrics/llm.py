"""The model picks a metric plan; it never writes SQL. Its reply must pass plan.validate or the rules answer instead."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .semantic import METRICS

TIMEOUT = 110
SYSTEM = (
    "You map a question about dental practice operations to one JSON object with keys metric, group_by, state, month, order, limit. "
    "metric is one of: " + ", ".join(METRICS) + ". group_by is practice, state, month or null. state is a two-letter code or null. "
    'month is like "2026-08" or null. order is "asc" or "desc". limit is a number or null. Reply with the JSON only. '
    'Example: Which practices had the most no-shows in Texas? -> {"metric": "no_show_rate", "group_by": "practice", "state": "TX", '
    '"month": null, "order": "desc", "limit": 5}'
)


@dataclass
class Reply:
    plan: dict | None
    tier: str
    label: str


def _gateway(question: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}], "max_tokens": 60}).encode(),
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


def plan_from_model(question: str, visitor: str = "") -> Reply:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Reply(None, "offline", "no gateway configured: rule-based plan used")
    try:
        text, tier, label = _gateway(question, visitor)
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply(None, "offline", f"gateway {why}: rule-based plan used")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply(None, "offline", "gateway unreachable: rule-based plan used")
    if tier == "offline" or not text:
        return Reply(None, "offline", label or "gateway offline tier: rule-based plan used")
    plan = parse_json(text)
    if plan is None:
        return Reply(None, tier, f"{label}: reply was not JSON, rule-based plan used")
    return Reply(plan, tier, label)
