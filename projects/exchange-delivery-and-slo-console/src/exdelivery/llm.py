"""Plain-language notes through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states appears in the facts and it passes the blameless check;
otherwise the template is shown and the label says so."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .postmortem import blameless

SYSTEM = ("You are a site reliability engineer writing a short note for the on-call channel. In at most two short sentences, in plain words, say what happened and what the next step is. "
          "Use only the facts given. Do not add numbers that are not in the facts. Describe systems and processes, never people.")
TIMEOUT = 30
BUSY_RETRIES = 2


@dataclass
class Note:
    text: str
    tier: str
    label: str
    grounded: bool


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts) and blameless(reply)


def rollout_facts(r: dict) -> tuple[str, str]:
    if r["outcome"] == "promoted":
        text = f"Release {r['title']}: all {len(r['stages'])} stages passed their gates in {r['minutes']} minutes and the release was promoted to 100%."
        return text, text
    st = r["stages"][-1]
    bad = "; ".join(f"{g['label'].split(' (')[0]} {g['value']:g} (limit {g['limit']:g})" for g in st["gates"] if g["status"] == "fail")
    facts = f"Rollout {r['title']} rolled back at stage {r['rolled_back_at']}: {bad}. {r['exposed_orders']} orders exposed against {r['all_at_once_orders']} for an all-at-once release."
    template = f"Rolled back at stage {r['rolled_back_at']}: {bad}. {r['exposed_orders']} orders were exposed instead of about {r['all_at_once_orders']} for an all-at-once release."
    return facts, template


def investigation_facts(inv: dict) -> tuple[str, str]:
    c = inv["conclusion"]
    if c["verdict"] == "no_action":
        text = f"{inv['alert']['name']}: {c['label']}. Evidence: {inv['steps'][0]['summary']}. No action is recommended."
        return text, text
    if c["verdict"] == "inconclusive":
        text = f"{inv['alert']['name']}: no hypothesis cleared the bar. A human should take over."
        return text, text
    rb = inv["runbook"]
    ev = next((s["summary"] for s in inv["steps"] if s["evidence"] in c["evidence"] and s["outcome"] == "supports"), "")
    facts = f"Alert {inv['alert']['name']}. Likely cause: {c['label']} (score {c['score']}). Evidence: {ev}. Runbook: {rb['title']}, section {rb['section']}. The proposed action needs approval."
    template = f"Likely cause: {c['label']}. {ev}. Runbook: {rb['title']} ({rb['section']}). The proposed action waits for approval."
    return facts, template


def postmortem_facts(pm: dict) -> tuple[str, str]:
    if not pm["needed"]:
        return pm["reason"], pm["reason"]
    return pm["summary"], pm["summary"]


def _gateway(prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


def narrate(facts: str, template: str, visitor: str = "", max_tokens: int = 70) -> Note:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        for attempt in range(BUSY_RETRIES):
            try:
                text, tier, label = _gateway(facts, visitor, max_tokens)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < BUSY_RETRIES - 1 and _retryable(exc):
                    time.sleep(min(int(exc.headers.get("retry-after") or 10), 12))
                    continue
                raise
    except urllib.error.HTTPError as exc:
        return Note(template, "offline", f"gateway busy or limited (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(template, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Note(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Note(template, tier, f"{label}: reply rejected (stated a number not in the facts, or failed the blameless check), template shown", False)
    return Note(text, tier, label, True)
