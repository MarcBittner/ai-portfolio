"""Model calls through the shared gateway. The model reads and phrases; code verifies and decides.

Extraction counts only when its quote is in the email (profile.merge_model). A brief is kept only if
every number in it is in the computed facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 110

EXTRACT_SYSTEM = ('You read a merchant email. Reply with one JSON object with exactly four keys: "platform" ("shopify", "bigcommerce", "custom" '
                  'or "unknown"; "custom" means a storefront the merchant built themselves), "platform_quote" (at most 8 words copied from the email '
                  'that show the platform), "capture" ("immediate", "on_ship" or "unknown"), "capture_quote" (at most 8 words copied from the email '
                  'that show when the card is charged; "on_ship" if money is taken after the goods are sent or leave the warehouse, "unknown" only if the email says nothing about it). Example email: "We wrote our own cart and charge the card once the parcel is sent." '
                  'Example reply: {"platform": "custom", "platform_quote": "We wrote our own cart", "capture": "on_ship", '
                  '"capture_quote": "charge the card once the parcel is sent"}')
BRIEF_SYSTEM = ("You prepare an engineering manager for a merchant integration call. In at most three short sentences say what to scope, "
                "what to fix first and what to ask. Use only the facts given. Do not add numbers that are not in the facts.")


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    ok: bool


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Reply("", "offline", "no gateway configured: rule-based result only", False)
    try:
        text, tier, label = _gateway(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply("", "offline", f"gateway {why}: rule-based result only", False)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply("", "offline", "gateway unreachable: rule-based result only", False)
    if tier == "offline" or not text:
        return Reply("", "offline", label or "gateway offline tier: rule-based result only", False)
    return Reply(text, tier, label, True)


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def extract(notes: str, visitor: str = "") -> tuple[dict | None, Reply]:
    r = _call(EXTRACT_SYSTEM, f"Email: {notes}", visitor, 110)
    if not r.ok:
        return None, r
    d = parse_json(r.text)
    if d is None:
        return None, Reply("", r.tier, f"{r.label}: reply was not valid JSON, rule-based result only", False)
    return d, r


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def brief_template(f: dict) -> str:
    head = f"{f['platform']} on {f['gateway']}: about {f['days']} working days of integration work."
    fix = f" Fix first: {f['top_finding'].replace('_', ' ')} ({f['errors']} blocking, {f['warnings']} warnings in the replay)." if f["top_finding"] else " The webhook replay is clean."
    ask = f" Ask {f['questions']} open question(s) before quoting a date." if f["questions"] else ""
    return head + fix + ask


def brief(facts: dict, visitor: str = "") -> Reply:
    template = brief_template(facts)
    blob = json.dumps(facts, sort_keys=True)
    r = _call(BRIEF_SYSTEM, f"Facts: {blob}", visitor, 90)
    if not r.ok:
        return Reply(template, r.tier, r.label, True)
    if not grounded(r.text, blob):
        return Reply(template, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
