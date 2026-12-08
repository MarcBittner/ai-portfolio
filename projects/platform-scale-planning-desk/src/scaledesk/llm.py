"""Model calls through the shared LLM gateway. The model phrases; code validates every reply."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 90
RULES = ("Write at most three short sentences. Every sentence must end with the id of the fact it uses in square brackets, like [F1]. "
         "Use only the facts given. Do not write any number that is not in the cited fact.")
SYSTEMS = {
    "plan": "You are the head of platform engineering writing the summary of a six-month plan for the CTO. " + RULES,
    "vendor": "You are preparing the opening of a vendor price negotiation for the head of platform engineering. " + RULES,
    "support": "You are writing a short incident note for the Support team, in plain words and no jargon. " + RULES,
}
CITE = re.compile(r"\[(F\d+)\]")


@dataclass
class Out:
    text: str
    tier: str
    label: str
    grounded: bool
    reason: str = ""


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", text)))


def check_cited(reply: str, facts: list[dict]) -> str:
    """Empty string when every sentence cites a known fact and states only numbers that fact contains."""
    by_id = {f["id"]: f["text"] for f in facts}
    if not reply.strip() or len(reply) > 700:
        return "empty or too long"
    for sent in (s for s in re.split(r"(?<=[.!?])\s+", reply.strip()) if s):
        ids = CITE.findall(sent)
        if not ids:
            return "a sentence has no fact citation"
        unknown = [i for i in ids if i not in by_id]
        if unknown:
            return f"cites {unknown[0]}, which is not a fact"
        allowed = set().union(*(numbers(by_id[i]) for i in ids))
        extra = numbers(CITE.sub("", sent)) - allowed
        if extra:
            return f"states {sorted(extra)[0]}, which is not in the cited fact"
    return ""


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    try:
        return _call(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        info = _error_info(exc)
        exc.limit = info.get("limit", "")  # type: ignore[attr-defined]
        if exc.code == 429 and info.get("limit") == "busy" and info.get("retryable"):
            time.sleep(min(float(info.get("retry_after", 5)), 10))
            try:
                return _call(system, prompt, visitor, max_tokens)
            except urllib.error.HTTPError as again:
                again.limit = _error_info(again).get("limit", "")  # type: ignore[attr-defined]
                raise
        raise


def _error_info(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read()).get("error", {})
    except (ValueError, AttributeError, OSError):
        return {}


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _failure(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        return "model busy right now" if getattr(exc, "limit", "") == "busy" else "gateway visitor limit reached for now"
    if isinstance(exc, TimeoutError | urllib.error.URLError) and "timed out" in str(exc):
        return "model did not answer in time"
    return "gateway unreachable"


def draft(kind: str, facts: list[dict], template: str, visitor: str = "") -> Out:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Out(template, "offline", "deterministic template (no gateway configured)", True)
    prompt = "Facts:\n" + "\n".join(f"[{f['id']}] {f['text']}" for f in facts) + "\nParagraph:"
    try:
        text, tier, label = _gateway(SYSTEMS[kind], prompt, visitor, 150)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return Out(template, "offline", f"{_failure(exc)}: deterministic template", True)
    if tier == "offline" or not text:
        return Out(template, "offline", label or "gateway offline tier: deterministic template", True)
    why = check_cited(text, facts)
    if why:
        return Out(template, tier, f"{label}: reply rejected ({why}), template shown", False, why)
    return Out(text, tier, label, True)
