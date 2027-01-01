"""The note to the funder. The browser writes it from the computed results; a model may only reword it, and code checks it."""

import json
import os
import re
import time
import urllib.request
from collections import deque
from http.client import HTTPException
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints, ValidationError, field_validator

IDS = ["main", "learners", "version", "contrast"]
HOURLY_CAP = 60
calls: deque[float] = deque()

SYSTEM = (
    "You edit a short note from the lead researcher of a school trial to the funder. You get JSON with opening, claims "
    "and plan. Return the same JSON with the same ids and statuses, each text reworded in plain, warm, direct English. "
    "Keep each number, and add no number, fact or promise. Keep the words 'cannot keep' where the status is lost, "
    "'limits' where it is limits and 'stands' where it is stands. Return only the JSON."
)
# The model's text must carry its status in words, so a reader cannot take a lost promise for a kept one.
MUST_SAY = {"lost": "cannot keep", "limits": "limits", "stands": "stands"}
COUNT_WORDS = (
    r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|twenty|thirty|forty|fifty|hundred|thousand|"
    r"half|third|quarter|twice|double|doubled|triple|most|majority)\b"
)
OVERCLAIM = r"\b(prov(?:e|es|ed|en)|guarantee[sd]?|definitely|effective|works|succeeded|success|breakthrough)\b"


class Claim(BaseModel):
    id: Literal["main", "learners", "version", "contrast"]
    status: Literal["stands", "limits", "lost"]
    text: Annotated[str, StringConstraints(min_length=1, max_length=600)]


class Facts(BaseModel):
    opening: Annotated[str, StringConstraints(min_length=1, max_length=900)]
    claims: list[Claim]
    plan: Annotated[str, StringConstraints(min_length=1, max_length=1200)]

    @field_validator("claims")
    @classmethod
    def each_claim_once(cls, v: list[Claim]) -> list[Claim]:
        if [c.id for c in v] != IDS:
            raise ValueError(f"claims must be {', '.join(IDS)}, in that order")
        return v


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def words(pattern: str, text: str) -> set[str]:
    return set(re.findall(pattern, text.lower()))


def parse(text: object) -> Facts:
    """A gateway may send a list or nothing where text belongs; that fails like any other wrong form."""
    return Facts.model_validate_json(re.sub(r"^\s*```(?:json)?|```\s*$", "", text if isinstance(text, str) else ""))


def problem(text: object, facts: Facts) -> str:
    """Why a model draft may not be shown, or an empty string."""
    try:
        draft = parse(text)
    except ValidationError as e:
        if "claims must be" in str(e):
            return "it changed the list of claims"
        return "it was not in the form asked for"
    pairs = [(facts.opening, draft.opening), (facts.plan, draft.plan)]
    for ours, theirs in zip(facts.claims, draft.claims, strict=True):
        if ours.status != theirs.status:
            return f"it changed the status of the {ours.id} claim"
        if MUST_SAY[ours.status] not in theirs.text.lower():
            return f'it did not say "{MUST_SAY[ours.status]}" for the {ours.id} claim'
        pairs.append((ours.text, theirs.text))
    for ours, theirs in pairs:
        if extra := numbers(theirs) - numbers(ours):
            return f"it added the number {min(extra)}"
        if gone := numbers(ours) - numbers(theirs):
            return f"it left out the number {min(gone)}"
        for pattern in (COUNT_WORDS, OVERCLAIM):
            if extra := words(pattern, theirs) - words(pattern, ours):
                return f'it added the word "{min(extra)}"'
        if len(theirs) > 2 * len(ours) + 80:
            return "it was too long"
    return ""


def ask(facts: Facts, visitor: str) -> object:
    body = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": facts.model_dump_json()}],
        "max_tokens": 1200,
    }
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    headers = {"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "school-trial-claim-rescue"}
    if key := os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), headers), timeout=25) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def write(facts: Facts, visitor: str = "") -> dict:
    def rules(reason: str) -> dict:
        return {"source": "rules", "reason": reason, "note": facts.model_dump()}

    if not os.environ.get("LLM_GATEWAY_URL"):
        return rules("No model is connected here.")
    now = time.monotonic()
    while calls and now - calls[0] > 3600:
        calls.popleft()
    if len(calls) >= HOURLY_CAP:
        return rules("The model has reached its limit for this hour.")
    calls.append(now)
    try:
        text = ask(facts, visitor)
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        return rules("The model did not answer.")
    if why := problem(text, facts):
        return rules(f"A model draft was refused: {why}.")
    return {"source": "model", "reason": "Code checked its numbers and statuses against the results. Read the wording yourself before you send it.",
            "note": parse(text).model_dump()}
