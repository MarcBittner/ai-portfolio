"""Decides from a defect note which kind of test could have caught it. Rules first; a model may help with what they cannot place."""
import json
import os
import re

import httpx

from .records import CAUSES

WORDS = {
    "contract": r"schema|payload|field (?:is |was )?(?:missing|renamed)|renamed field|api version|contract|event (?:was )?(?:missing|dropped)|unknown field",
    "money": r"\btax\b|\bvat\b|currency|rounding|rounded|\bamounts?\b|\btotals?\b|exchange rate|discount",
    "screen": r"button|\bpage\b|screen|\bform\b|layout|dropdown|\bclick",
    "access": r"permission|\broles?\b|unauthori[sz]ed|another company|other company|could see",
    "speed": r"time[ds]? ?out|\bslow\b|latency|took (?:over |more than )?\d+ (?:seconds|minutes)",
}
SYSTEM = ("You sort software defect notes by which kind of automated test could have caught them. Causes: "
          + "; ".join(f"{k} = {v}" for k, v in CAUSES.items())
          + '. Answer only with a JSON list: [{"id": "...", "cause": "one of the causes or none", "words": "2 to 8 words copied exactly from the note"}].')


def matches(note: str) -> list[str]:
    return [c for c, w in WORDS.items() if re.search(w, note.lower())]


def by_rule(note: str) -> str:
    """A cause only when exactly one fits. Two fitting causes are left to a person."""
    found = matches(note)
    return found[0] if len(found) == 1 else ""


def rule_reading(item: dict) -> dict:
    found = matches(item["note"])
    why = f"The note fits {len(found)} causes. Choose one." if found else "No known word in the note. Choose by hand."
    return {"id": item["id"], "cause": found[0] if len(found) == 1 else "", "words": "", "source": "rules", "why": "" if len(found) == 1 else why}


def flat(text: str) -> str:
    return " ".join(re.sub(r"[^\w ]", " ", text.lower()).split())


def accept(item: dict, said: object) -> dict:
    """The model's cause counts only when it is on the list and its quoted words stand in the note."""
    back = rule_reading(item)
    if not isinstance(said, dict):
        return {**back, "why": "The model skipped this note. " + back["why"]}
    cause, words = said.get("cause"), said.get("words")
    if cause not in CAUSES:
        return {**back, "why": "The model found no cause. " + back["why"]}
    if not isinstance(words, str) or len(flat(words).split()) < 2 or f" {flat(words)} " not in f" {flat(item['note'])} ":
        return {**back, "why": "The model's answer was refused: its quote is not in the note. " + back["why"]}
    return {"id": item["id"], "cause": cause, "words": words[:120], "source": "model", "why": ""}


async def read_notes(items: list[dict], visitor: str = "") -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    why = "No model is connected. Rules read the notes."
    if url:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(25, connect=5)) as c:
                r = await c.post(f"{url}/v1/chat/completions", headers={"x-visitor-id": visitor}, json={
                    "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(items)}], "max_tokens": 900})
            r.raise_for_status()
            body = r.json()
            if body.get("x_tier") == "offline":
                raise ValueError("offline")
            text = body["choices"][0]["message"]["content"]
            said = json.loads(text[text.index("["):text.rindex("]") + 1])
            by_id = {str(x["id"]): x for x in said if isinstance(x, dict) and "id" in x}
            return {"source": "model", "label": str(body.get("x_label") or body.get("model") or "language model")[:80], "why": "",
                    "readings": [accept(i, by_id.get(i["id"])) for i in items]}
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
            why = "The model did not give a usable answer. Rules read the notes."
    return {"source": "rules", "label": "Rules, no model", "why": why, "readings": [rule_reading(i) for i in items]}
