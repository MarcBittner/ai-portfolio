"""Model calls through the shared LLM gateway. The model phrases or proposes; code validates every reply."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import triage as tg

TIMEOUT = 45
SYS_NARRATE = ("You are a network on-call engineer writing for the tenants who are affected. In at most two short sentences, say what the "
               "facts mean for them. Use only the facts given. Do not add numbers that are not in the facts.")
SYS_INCIDENT = ("You are a network on-call engineer writing a two-sentence incident summary for the team. State the tested cause given in the "
                "facts and the evidence behind it. Do not suggest another cause. Use only the facts; do not add numbers that are not in the facts.")
SYS_CLASSIFY = "You classify a network incident. Reply with exactly one cause id from the list and nothing else."


@dataclass
class Out:
    text: str
    tier: str
    label: str
    grounded: bool


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 500 and numbers(reply) <= numbers(facts)


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    try:
        return _call(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        info = _error_info(exc)
        if exc.code == 429 and info.get("limit") == "busy" and info.get("retryable"):
            time.sleep(min(float(info.get("retry_after", 5)), 10))
            try:
                return _call(system, prompt, visitor, max_tokens)
            except urllib.error.HTTPError as again:
                again.limit = _error_info(again).get("limit", "")  # type: ignore[attr-defined]
                raise
        exc.limit = info.get("limit", "")  # type: ignore[attr-defined]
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
    return "gateway unreachable"


def narrate(facts: str, template: str, visitor: str = "", system: str = SYS_NARRATE) -> Out:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Out(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(system, f"Facts: {facts}", visitor, 70)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return Out(template, "offline", f"{_failure(exc)}: deterministic template", True)
    if tier == "offline" or not text:
        return Out(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Out(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Out(text, tier, label, True)


def opinion(case: dict, code_cause: str, visitor: str = "") -> dict:
    """The model picks a cause from the closed list; code checks the pick and compares it with the tested hypotheses."""
    ids = [c for c in tg.CAUSES if c != "unknown"]
    base = {"cause": None, "code_cause": code_cause, "tier": "offline", "label": "", "status": "offline"}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**base, "label": "no gateway configured: the tested hypotheses above are the answer"}
    prompt = (f"Alert: {case['alert']}\nFindings read from the telemetry:\n- " + "\n- ".join(tg.findings(case)) + "\n"
              "Cause ids:\n" + "\n".join(f"{c}: {tg.CAUSES[c]}" for c in ids) + "\nCause id:")
    try:
        text, tier, label = _gateway(SYS_CLASSIFY, prompt, visitor, 8)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return {**base, "label": f"{_failure(exc)}: the tested hypotheses above are the answer"}
    base.update(tier=tier, label=label)
    if tier == "offline" or not text:
        return {**base, "label": label or "gateway offline tier: the tested hypotheses above are the answer"}
    pick = next((c for c in ids if c in text.lower().replace("-", "_").replace(" ", "_")), None)
    if pick is None:
        return {**base, "status": "rejected", "reason": f"`{text[:40]}` is not one of the {len(ids)} cause ids"}
    return {**base, "cause": pick, "status": "agrees" if pick == code_cause else "differs",
            "reason": "" if pick == code_cause else "a valid cause, but the evidence tests above do not support it"}
