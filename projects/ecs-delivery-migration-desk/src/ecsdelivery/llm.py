"""Plain-language notes through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states appears in the facts;
otherwise the template is shown and the label says so."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a platform engineer writing a short note for a pull-request review. In at most two short sentences, in plain words, "
          "say what the review found and what the next step is. Use only the facts given. Do not add numbers that are not in the facts.")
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
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def stack_facts(review: dict) -> tuple[str, str]:
    if review["verdict"] == "pass":
        text = f"Plan {review['title']} ({review['env']}): {len(review['changes'])} changes, no findings, safe to apply."
        return text, text
    rules = ", ".join(f["rule"] for f in review["findings"])
    blocks = sum(1 for f in review["findings"] if f["severity"] == "block")
    warns = len(review["findings"]) - blocks
    first = review["findings"][0]["text"]
    facts = f"Plan {review['title']} in {review['env']}: verdict {review['verdict']} with {blocks} blocking and {warns} warnings ({rules}). First finding: {first}."
    template = f"{review['verdict'].replace('_', ' ').capitalize()} ({blocks} blocking, {warns} warnings): {first}."
    return facts, template


def pipeline_facts(audit: dict) -> tuple[str, str]:
    if not audit["findings"]:
        text = f"Workflow {audit['title']} passes every check: OIDC role assumption, reusable workflow, digest promotion, environment-scoped roles and automatic rollback."
        return text, text
    blocks = sum(1 for f in audit["findings"] if f["severity"] == "block")
    rules = ", ".join(dict.fromkeys(f["rule"] for f in audit["findings"]))
    first = audit["findings"][0]["text"]
    facts = f"Workflow {audit['title']}: verdict {audit['verdict']} with {blocks} blocking findings ({rules}). First finding: {first}."
    template = f"{audit['verdict'].capitalize()} with {blocks} blocking findings: {first}."
    return facts, template


def migration_facts(sim: dict) -> tuple[str, str]:
    if sim["outcome"] == "promoted":
        text = f"{sim['title']}: revision {sim['new_revision']} passed all {len(sim['stages'])} stages in {sim['minutes']} minutes and is active on {sim['service']}."
        return text, text
    bad = ", ".join(sim["breached"])
    facts = f"{sim['title']}: revision {sim['new_revision']} failed at stage {sim['rolled_back_at']} ({bad}); automatic rollback restored revision {sim['active_revision']} in {sim['rollback_seconds']} seconds."
    template = f"Rolled back at stage {sim['rolled_back_at']} ({bad}); revision {sim['active_revision']} is active again after {sim['rollback_seconds']} seconds."
    return facts, template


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
        return Note(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Note(text, tier, label, True)
