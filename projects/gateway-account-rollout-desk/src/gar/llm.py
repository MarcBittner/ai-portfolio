"""Model calls through the shared gateway. The model reads and phrases; code scores and decides.

A ticket theme from the model counts only if the quote it gives is in the ticket; a customer update is
kept only if every number in it is in the computed facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 110

DESCRIBE = {
    "rate_limit": "requests are throttled or rejected for sending too many", "budget": "a team's spend budget ran out and calls stop",
    "auth_key": "a key or login is rejected", "latency_timeout": "calls are slow or time out",
    "provider_outage": "the upstream model provider is failing", "feature_gap": "asks for a capability that does not exist",
    "other": "none of the above"}


def classify_system(allowed: list[str]) -> str:
    opts = "; ".join(f"{c} = {DESCRIBE[c]}" for c in allowed)
    return (f"You read one support ticket from a customer of an AI gateway proxy and pick its theme. Themes: {opts}. "
            'Reply with one JSON object only: {"category": <theme>, "quote": at most 8 exact words copied from the ticket}.')


UPDATE_SYSTEM = ("You write a short Slack message from a customer engineer to a developer team using an AI gateway. In at most three "
                 "short sentences: what we found, what we are changing, and when you will follow up. Use only the facts given. "
                 "Do not add numbers that are not in the facts.")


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


def quote_in(quote: str, text: str) -> bool:
    q = " ".join(str(quote).lower().split()).strip(" .\"'")
    return len(q) >= 4 and q in " ".join(text.lower().split())


def classify_ticket(text: str, allowed: list[str], visitor: str = "") -> tuple[dict | None, Reply]:
    r = _call(classify_system(allowed), f"Ticket: {text}", visitor, 50)
    if not r.ok:
        return None, r
    d = parse_json(r.text)
    if d is None or d.get("category") not in allowed or not quote_in(d.get("quote", ""), text):
        return None, Reply("", r.tier, f"{r.label}: reply was not a valid, quoted classification, rule-based result only", False)
    return d, r


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def update_template(f: dict) -> str:
    fixes = ", ".join(f["fix_first"]) or "nothing blocking"
    return (f"Hi {f['team']}: your account is {f['tier'].replace('_', ' ')} (score {f['score']}). "
            f"We are changing: {fixes}. We will check usage again in {f['follow_up_days']} days.")


def narrate_update(facts: dict, visitor: str = "") -> Reply:
    blob = json.dumps(facts, sort_keys=True)
    r = _call(UPDATE_SYSTEM, f"Facts: {blob}", visitor, 90)
    if not r.ok:
        return Reply(update_template(facts), r.tier, r.label, True)
    if not grounded(r.text, blob):
        return Reply(update_template(facts), r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
