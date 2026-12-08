"""The shared LLM gateway. The model proposes and phrases; code parses, gates and measures what it says."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 55
ADVISOR_SYSTEM = ('You cut metric cardinality. Reply with one JSON object only: {"rules":[...],"why":"under 20 words"}. At most 4 rules. Rule forms: '
                  '{"op":"drop_label","metric":M,"label":L} {"op":"drop_metric","metric":M} {"op":"keep_buckets","metric":M,"buckets":["1","+Inf"]} {"op":"hot_days","days":N}')
SUMMARY_SYSTEM = "Summarise this incident for senior leaders in at most two short sentences. Use only the facts given. Do not add numbers that are not in the facts."


@dataclass
class Reply:
    text: str
    tier: str
    label: str


def chat(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return Reply("", "offline", "no model gateway configured")
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                data = json.loads(resp.read())
            tier, label = str(data.get("x_tier", "")), str(data.get("x_label", ""))
            if tier == "offline":
                return Reply("", "offline", label or "gateway offline tier")
            return Reply(data["choices"][0]["message"]["content"].strip(), tier, label)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt == 1:
                time.sleep(10)
                continue
            return Reply("", "offline", f"gateway busy or limited (HTTP {exc.code})")
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError, OSError):
            return Reply("", "offline", "gateway unreachable")
    return Reply("", "offline", "gateway unreachable")


def parse_rules(text: str) -> tuple[object, str]:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("the reply holds no JSON object")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        raise ValueError("the reply is not valid JSON") from None
    return data.get("rules"), str(data.get("why", ""))[:200]


def grounded(reply: str, facts: str) -> bool:
    number = r"\d+(?:\.\d+)?"
    return bool(reply.strip()) and len(reply) <= 600 and set(re.findall(number, reply)) <= set(re.findall(number, facts))
