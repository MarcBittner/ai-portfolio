"""Change record through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every number it states
appears in those facts and an mTLS gap is quoted as computed; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a release engineer writing a change record. Write one or two short sentences. Start with the verdict "
          "word (promote, hold or roll back), then give the reason from the facts. Use only the facts given. "
          "Do not add numbers that are not in the facts.")
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Note:
    text: str
    tier: str
    label: str
    grounded: bool


def facts_text(scn: dict, res: dict) -> str:
    ch = scn["change"]
    return (f"Verdict: {res['verdict']}. " + " ".join(res["reasons"]) +
            f" Change: {ch['summary']} ({ch['ref_from']} to {ch['ref_to']}) on {scn['service']} at {scn['weight']}% of traffic.")


def template(scn: dict, res: dict) -> str:
    return facts_text(scn, res)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def states_verdict(reply: str, verdict: str) -> bool:
    low = reply.lower()
    return (("roll back" in low or "rollback" in low) if verdict == "rollback" else verdict in low)


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


_LEAK = re.compile(r"\d+ requests reached the canary without mTLS, \d+ on the baseline")
_PRAISE = re.compile(r"\b(?:success\w*|succeed\w*|passed|correctly|properly|effective\w*|healthy|safe(?:ly)?)\b"
                     r"|\bno (?:plaintext|unencrypted|insecure)\w*(?![^.]*baseline)|\bmTLS (?:is |was )?(?:on|enabled|enforced)\b"
                     r"|\b(\d+) (?:out )?of \1\b|\ball \d+\b|\b100 ?%", re.I)


_ENOUGH = re.compile(r"\b(?:meets?|met|satisf\w*|sufficient|adequate)\b", re.I)


def contradicts(reply: str, facts: str) -> bool:
    """For an mTLS gap, small models garble paraphrases, so the computed finding must be quoted as is."""
    if "needed for a verdict" in facts and _ENOUGH.search(reply):
        return True
    found = _LEAK.search(facts)
    if not found:
        return False
    return found[0].lower() not in reply.lower() or bool(_PRAISE.search(reply))


def trim(text: str) -> str:
    cut = text.rfind(".")
    return text[: cut + 1] if cut > 20 else text


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                           {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt:
                raise
            time.sleep(min(float(exc.headers.get("Retry-After") or 10), 15))
    return (body["choices"][0]["message"]["content"].strip(),
            str(body.get("x_tier", "")), str(body.get("x_label", "")))


def change_record(scn: dict, res: dict, visitor: str = "") -> Note:
    fallback = template(scn, res)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts = facts_text(scn, res)
    try:
        found = _LEAK.search(facts)
        hint = f' Quote this sentence word for word: "{found[0]}."' if found else ""
        text, tier, label = _gateway(f"Facts: {facts}{hint}", visitor)
    except urllib.error.HTTPError as exc:
        return Note(fallback, "offline", f"gateway busy (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Note(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    text = trim(text)
    if not states_verdict(text, res["verdict"]):
        return Note(fallback, tier, f"{label}: reply rejected (does not state the verdict), template shown", False)
    if not grounded(text, facts):
        return Note(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    if contradicts(text, facts):
        return Note(fallback, tier, f"{label}: reply rejected (contradicts the computed finding), template shown", False)
    return Note(text, tier, label, True)
