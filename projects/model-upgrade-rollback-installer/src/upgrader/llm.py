"""The model writes the handoff note to the customer's platform team. It is shown only if it keeps to the facts."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You write a short handoff note, three sentences at most, from a vendor engineer to a hospital's platform team about a software upgrade. "
          "Use only the facts given. Do not add numbers. Say what happened and what happens next.")
TIMEOUT = 45

# Check names state what should be true; a note needs what went wrong.
WENT_WRONG = {
    "Bundle is the one that was signed": "the release bundle does not match the signed one",
    "Upgrade path is supported": "your installed version is too old to upgrade directly to this release",
    "Migration keeps the old version working": "the database change in this release would have made it impossible to go back",
    "Smallest batch fits on a worker": "your workers do not have enough memory for this release",
    "New version becomes ready": "the new version never started",
    "Release test cohort matches": "the new version scored our test patients wrongly",
    "Average risk on their patients barely moves": "the new version scored your patients very differently from the old one",
    "Number flagged high risk barely moves": "the new version flagged a very different number of your patients as high risk",
    "Fast enough on their hardware (simulated)": "the new version was too slow on your hardware",
    "Every patient has a new score": "some patients did not get a new score",
}


def facts(result: dict) -> str:
    head = f"Upgrade of the risk model service at {result['site']} from {result['from']} to {result['to']}."
    if result["outcome"] == "upgraded":
        extra = " One backfill batch ran out of memory and resumed with a smaller batch." if any(s["state"] == "warn" for s in result["steps"]) else ""
        return f"{head} It succeeded and {result['to']} is live.{extra} The old scores are kept, so you can revert in one step. No action is needed."
    if result["outcome"] == "blocked":
        return f"{head} It did not start because {WENT_WRONG[result['reason']]}. Nothing was changed. We will send a corrected plan."
    return (f"{head} We rolled it back because {WENT_WRONG[result['reason']]}. You are still on {result['from']} and your data is as it was. "
            "We will find the cause before trying again.")


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)*", text))


def contradicts(text: str, outcome: str) -> bool:
    low = text.lower()
    if outcome == "upgraded":
        return bool(re.search(r"rolled (it )?back|failed to upgrade|did not (start|succeed)|unsuccessful", low))
    return bool(re.search(r"(successfully|was successful|succeeded|is (now )?live)", low))


def note(result: dict, visitor: str = "") -> dict:
    fact = facts(result)
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return {"tier": "offline", "label": "no model configured: template shown", "text": fact}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Facts: {fact}"}], "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return {"tier": "offline", "label": "model unreachable: template shown", "text": fact}
    tier, label = str(body.get("x_tier", "")), str(body.get("x_label", ""))
    cut = text.rfind(".")
    text = text[: cut + 1] if cut > 20 else text
    if tier == "offline" or not text:
        return {"tier": "offline", "label": "model offline: template shown", "text": fact}
    if not numbers(text) <= numbers(fact) or contradicts(text, result["outcome"]) or len(text) > 600:
        return {"tier": tier, "label": f"{label}: draft rejected (it did not match the facts), template shown", "text": fact}
    return {"tier": tier, "label": label, "text": text}
