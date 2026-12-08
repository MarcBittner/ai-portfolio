"""Model calls through the shared gateway. The model reads and phrases; code scores and decides.

Classification: a category counts only if the quote it gives is in the use-case text (signals.model_signal).
Narration: kept only if every number is in the computed facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .signals import CATEGORIES

TIMEOUT = 110

CLASSIFY_SYSTEM = (f"You read the use-case sentence of a GPU platform signup. Reply with one JSON object only: "
                   f'{{"category": one of {list(CATEGORIES)}, "quote": at most 10 exact words copied from the text that justify it}}.')
NARRATE_SYSTEM = ("You write for the on-call reviewer of a GPU inference platform. In at most three short sentences, say what to do with "
                  "this signup and why. Use only the facts given. Do not add numbers that are not in the facts.")
NODE_SYSTEM = ("You write for a platform engineer onboarding a customer's GPU host. In at most three short sentences, say what to fix first "
               "and in what order. Use only the facts given. Do not add numbers that are not in the facts.")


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


def classify(use_case: str, visitor: str = "") -> tuple[dict | None, Reply]:
    r = _call(CLASSIFY_SYSTEM, f"Use case: {use_case}", visitor, 50)
    if not r.ok:
        return None, r
    d = parse_json(r.text)
    if d is None or d.get("category") not in CATEGORIES:
        return None, Reply("", r.tier, f"{r.label}: reply was not a valid classification, rule-based result only", False)
    return d, r


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def review_template(f: dict) -> str:
    sig = ", ".join(f["signals"]) or "no fraud signals"
    if f["decision"] == "approve":
        return f"Approve: score {f['score']}, {sig}. Standard tier, {f['gpus']} GPUs, spend cap {f['spend_cap_usd']} dollars."
    if f["decision"] == "hold":
        return f"Hold for a person: score {f['score']} ({sig}). Trial tier only: {f['gpus']} GPU, {f['spend_cap_usd']} dollars, prepay required."
    return f"Reject: score {f['score']} ({sig}). No compute is granted."


def node_template(f: dict) -> str:
    if f["verdict"] == "admit":
        return f"All {f['passed']} checks passed on {f['gpu_count']} GPUs; the node can join with the generated labels and taint."
    return f"{len(f['blockers'])} blocking check(s) failed: {', '.join(f['blockers'])}. Fix them in that order, then rerun; no manifest is issued until then."


def _narrate(system: str, template: str, facts: dict, visitor: str) -> Reply:
    blob = json.dumps(facts, sort_keys=True)
    r = _call(system, f"Facts: {blob}", visitor, 90)
    if not r.ok:
        return Reply(template, r.tier, r.label, True)
    if not grounded(r.text, blob):
        return Reply(template, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r


def narrate_review(facts: dict, visitor: str = "") -> Reply:
    return _narrate(NARRATE_SYSTEM, review_template(facts), facts, visitor)


def narrate_node(facts: dict, visitor: str = "") -> Reply:
    return _narrate(NODE_SYSTEM, node_template(facts), facts, visitor)
