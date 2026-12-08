"""Client for the shared free LLM gateway (OpenAI-compatible). No key lives here.

Without LLM_GATEWAY_URL the agent runs on its deterministic offline path, which is the path the
tests and the eval use. The gateway reports which tier answered; the UI shows it.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from .warehouse import SCHEMA

SQL_SYSTEM = (
    "You write one read-only SQLite SELECT for a marketing warehouse. Tables and columns: "
    + "; ".join(f"{t}({', '.join(c)})" for t, c in SCHEMA.items())
    + ". segment in vip|loyal|new|lapsed; region in na-west|na-east|emea|apac; "
      "channel in email|sms|push; rates are percentages. Reply with the SQL only."
)
NARRATE_SYSTEM = (
    "You explain a query result to a marketer in two short sentences. Use only numbers that "
    "appear in the result. Cite a row by writing [row:<key>] using the exact key from the result."
)


class GatewayUnavailable(Exception):
    pass


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    tokens_in: int
    tokens_out: int


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 300) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayUnavailable("LLM_GATEWAY_URL is not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            raise GatewayUnavailable("gateway has no model reachable (offline tier)")
        u = d.get("usage", {})
        return Reply(d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"),
                     d.get("x_label", ""), u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
    except urllib.error.HTTPError as e:
        why = "visitor limit reached, try later" if e.code == 429 else f"HTTP {e.code}"
        raise GatewayUnavailable(f"gateway {why}") from e
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
        raise GatewayUnavailable(f"gateway failed: {e}") from e
