"""Model calls through the shared LLM gateway. The model phrases or proposes; code validates every reply."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import discover as dz

TIMEOUT = 45
SYS_NARRATE = ("You are a sales engineer writing the opening of a quote summary for the customer. In at most two short sentences, say what the "
               "design contains. Use only the facts given. Do not add numbers that are not in the facts.")
SYS_CLASSIFY = "You read network discovery call notes. Reply with exactly one pain id from the list, the customer's main pain, and nothing else."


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
        return "gateway visitor limit reached for now"
    return "gateway unreachable"


def narrate(facts: str, template: str, visitor: str = "") -> Out:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Out(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(SYS_NARRATE, f"Facts: {facts}", visitor, 70)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return Out(template, "offline", f"{_failure(exc)}: deterministic template", True)
    if tier == "offline" or not text:
        return Out(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Out(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Out(text, tier, label, True)


def opinion(notes: list[str], code_pain: str, visitor: str = "") -> dict:
    """The model picks the customer's main pain from the closed list; code compares the pick with its own count of cited notes."""
    base = {"pain": None, "code_pain": code_pain, "tier": "offline", "label": "", "status": "offline"}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**base, "label": "no gateway configured: the counted pain above is the answer"}
    prompt = "Call notes:\n" + "\n".join(f"{n}. {t}" for n, t in enumerate(notes, 1)) + "\nPain ids:\n" + "\n".join(dz.PAINS) + "\nMain pain id:"
    try:
        text, tier, label = _gateway(SYS_CLASSIFY, prompt, visitor, 8)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return {**base, "label": f"{_failure(exc)}: the counted pain above is the answer"}
    base.update(tier=tier, label=label)
    if tier == "offline" or not text:
        return {**base, "label": label or "gateway offline tier: the counted pain above is the answer"}
    pick = next((c for c in dz.PAINS if c in text.lower().replace("-", "_").replace(" ", "_")), None)
    if pick is None:
        return {**base, "status": "rejected", "reason": f"`{text[:40]}` is not one of the {len(dz.PAINS)} pain ids"}
    return {**base, "pain": pick, "status": "agrees" if pick == code_pain else "differs",
            "reason": "" if pick == code_pain else "a valid pain, but fewer cited requirements point to it"}
