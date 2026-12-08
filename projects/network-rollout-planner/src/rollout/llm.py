"""Model calls through the shared LLM gateway. The model phrases or proposes; code validates every reply."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import reqs as rq

TIMEOUT = 45
SYS_NARRATE = ("You are a solutions engineer writing for a customer. In at most two short sentences, say what the facts mean for the "
               "people affected. Use only the facts given. Do not add numbers that are not in the facts.")
SYS_MAP = "You map a customer sentence to the one requirement line that states it. Reply with the option number only."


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


def _failure(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        return "gateway visitor limit reached for now"
    return "gateway unreachable"


def map_note(note_id: str, sentence: str, reqs: list[dict], visitor: str = "") -> dict:
    """The model picks which requirement line a call-note sentence states; code checks the pick against the reviewed mapping."""
    expected = [rq.render(r) for r in reqs if r.get("note") == note_id]
    base = {"note": note_id, "sentence": sentence, "expected": expected, "chosen": None, "tier": "offline", "label": "", "status": "offline"}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**base, "label": "no gateway configured: reviewed mapping used"}
    options = "\n".join(f"{i}. {rq.render(r)}" for i, r in enumerate(reqs, 1))
    try:
        text, tier, label = _gateway(SYS_MAP, f"Sentence: {sentence}\nOptions:\n{options}\nOption number:", visitor, 4)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        return {**base, "label": f"{_failure(exc)}: reviewed mapping used"}
    base.update(tier=tier, label=label)
    if tier == "offline" or not text:
        return {**base, "label": label or "gateway offline tier: reviewed mapping used"}
    m = re.search(r"\d+", text)
    pick = int(m.group()) if m else 0
    if not 1 <= pick <= len(reqs):
        return {**base, "status": "rejected", "reason": f"`{text[:30]}` is not one of the {len(reqs)} options"}
    chosen = rq.render(reqs[pick - 1])
    return {**base, "chosen": chosen, "status": "agrees" if chosen in expected else "differs",
            "reason": "" if chosen in expected else "a valid option, but not the reviewed one"}
