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

from . import sim
from .postmortem import blameless

SYSTEM = ("You are a site reliability engineer writing a short note for a reliability review. In at most two short sentences, in plain words, say what the experiment showed and why. "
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


def hypothesis_facts(r: dict) -> tuple[str, str]:
    f = r["fault"]
    facts = (f"Experiment {f}. Hypothesis: success stays at or above {sim.HYP_SUCCESS * 100:g}% and p99 at or below {sim.HYP_P99_MS:g} ms. "
             f"The simulator predicts success {100 - r['during']['error_pct']:.1f}% and p99 {r['during']['p99_ms']:g} ms, so the hypothesis {'holds' if r['held'] else 'is violated'}.")
    return facts, facts


def postmortem_facts(pm: dict) -> tuple[str, str]:
    cf = " ".join(pm["contributing_factors"][:2])
    facts = f"{pm['summary']} {cf}".strip()
    return facts, facts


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
