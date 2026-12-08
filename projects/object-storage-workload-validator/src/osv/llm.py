"""Model calls through the shared gateway. The model proposes and phrases; code decides.

Extraction: the model may name the workload pattern and S3 features with a quote from the brief; profile.merge_model
keeps a feature only if the quote is really in the brief. Narration: kept only if every number is in the computed facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .profile import FEATURES, PATTERNS

TIMEOUT = 110

EXTRACT_SYSTEM = (f"You read a storage workload brief. Reply with one JSON object only: "
                  f'{{"pattern": one of {PATTERNS}, "features": [{{"name": one of {FEATURES}, "quote": exact words copied from the brief}}]}}. '
                  "List at most four features the brief needs.")
NARRATE_SYSTEM = ("You write for the customer's engineering lead. In at most three short sentences, state whether the workload is ready "
                  "for a production review and what blocks it. Use only the facts given. Do not add numbers that are not in the facts.")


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


def propose(brief: str, visitor: str = "") -> tuple[dict | None, Reply]:
    r = _call(EXTRACT_SYSTEM, f"Brief: {brief}", visitor, 140)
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


def template(f: dict) -> str:
    if f["verdict"] == "ready":
        return f"All {f['passed']} checks passed on {f['capacity_tb']} TB of {f['pattern']} data; the workload is ready for a production review."
    gaps = f"Product gaps: {', '.join(f['gaps'])}." if f["gaps"] else ""
    other = f" {f['other_failures']} other check(s) failed and need a configuration or workload fix." if f["other_failures"] else ""
    return f"{f['passed']} of {f['total']} checks passed on {f['capacity_tb']} TB of {f['pattern']} data; not ready. {gaps}{other}".strip()


def narrate(facts: dict, visitor: str = "") -> Reply:
    fallback = template(facts)
    r = _call(NARRATE_SYSTEM, f"Facts: {json.dumps(facts, sort_keys=True)}", visitor, 90)
    if not r.ok:
        return Reply(fallback, r.tier, r.label, True)
    if not grounded(r.text, json.dumps(facts, sort_keys=True)):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
