"""The note to the teams. A model writes the reasons, code checks them, and the settings are never the model's words."""
import asyncio
import json
import os
import re
import time
from collections import deque
from typing import Annotated

import httpx
from pydantic import BaseModel, Field, StringConstraints

Text = Annotated[str, StringConstraints(min_length=1, max_length=1000)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=120)]

MODEL_WAIT_S = 20
CALLS_PER_HOUR = 60
_recent: deque[float] = deque()


class Change(BaseModel):
    team: Name
    service: Name
    to: Name
    what: list[Text] = Field(min_length=1, max_length=4)
    without: Text


class Facts(BaseModel):
    journey: Name
    promise: Name
    worst_now: Text
    worst_after: Name
    changes: list[Change] = Field(min_length=1, max_length=12)
    not_asked: list[Name] = Field(default=[], max_length=16)

    def teams(self) -> list[str]:
        return list(dict.fromkeys(c.team for c in self.changes))


class Section(BaseModel):
    team: str
    reason: str = Field(max_length=600)


class Draft(BaseModel):
    opening: str = Field(min_length=20, max_length=600)
    teams: list[Section]


SYSTEM = (
    "You write a short note from a staff engineer to several engineering teams. Each team's own settings are sensible. "
    "They only fail together, so never blame a team. "
    'Answer with JSON only: {"opening": "...", "teams": [{"team": "...", "reason": "..."}]}. '
    "opening: two sentences on what a customer sees today and what the changes do. "
    "teams: one entry for each team in the facts, with its exact name. reason: at most two sentences on why this team's "
    "change matters to the others. Name every service this team calls, exactly as written. "
    "Use only numbers that are in the facts. Do not list the settings, they are printed under your text."
)

SPELLED = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
WORDS = {w: n for n, w in enumerate(SPELLED, 2)}
WORDS |= {"twice": 2, "double": 2, "doubles": 2, "triple": 3, "thrice": 3, "half": 0.5}


def numbers(text: str) -> set[float]:
    found = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}
    return found | {float(WORDS[w]) for w in re.findall(r"[a-z]+", text.lower()) if w in WORDS}


def problem(draft: Draft, facts: Facts) -> str:
    """Why this draft may not be shown, or an empty string."""
    want, got = facts.teams(), [s.team for s in draft.teams]
    if sorted(want) != sorted(got):
        return "it did not address exactly the teams in the plan"
    everything = draft.opening + " " + " ".join(s.reason for s in draft.teams)
    extra = numbers(everything) - numbers(facts.model_dump_json()) - {float(len(want)), float(len(facts.changes))}
    if extra:
        return f"it used a number that is not in the drill results ({min(extra):g})"
    for s in draft.teams:
        for c in facts.changes:
            if c.team == s.team and c.to.lower() not in s.reason.lower():
                return f"it did not tell {s.team} which call is meant ({c.to})"
    named = [t for t in facts.not_asked if t not in want and t.lower() in everything.lower()]
    if named:
        return f"it asked something of {named[0]}, which has no change in the plan"
    if re.search(r"\b(blame|fault of|careless|negligen\w+|guarantee\w*)\b", everything, re.IGNORECASE):
        return "it blamed a team or promised too much"
    return ""


def by_rule(facts: Facts) -> Draft:
    opening = (
        f"{facts.worst_now} Every team's own settings are sensible; they fail only together. "
        f"With the changes below every drill passes and the longest wait is {facts.worst_after}, "
        f"inside the promise of {facts.promise}."
    )
    sections = []
    for team in facts.teams():
        reasons = [f"On the call from {c.service} to {c.to}: without this change, {c.without}"
                   for c in facts.changes if c.team == team]
        sections.append(Section.model_construct(team=team, reason=" ".join(reasons)))
    return Draft.model_construct(opening=opening, teams=sections)


async def gateway(prompt: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 900}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    async with httpx.AsyncClient(timeout=MODEL_WAIT_S) as client:
        r = await client.post(url, json=body, headers={"user-agent": "cross-team-failure-drill"})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")


def parse(text: str) -> Draft:
    start, end = text.find("{"), text.rfind("}")
    return Draft.model_validate(json.loads(text[start:end + 1]))


def over_limit(now: float) -> bool:
    while _recent and now - _recent[0] > 3600:
        _recent.popleft()
    if len(_recent) >= CALLS_PER_HOUR:
        return True
    _recent.append(now)
    return False


async def write(facts: Facts, chat=gateway) -> dict:
    def answer(draft: Draft, source: str, label: str, why: str) -> dict:
        order = {s.team: s.reason for s in draft.teams}
        return {"source": source, "label": label, "why": why, "opening": draft.opening,
                "teams": [{"team": t, "reason": order[t],
                           "changes": [{"call": f"{c.service} to {c.to}", "what": c.what}
                                       for c in facts.changes if c.team == t]} for t in facts.teams()]}

    if not os.environ.get("LLM_GATEWAY_URL"):
        why = "No model is connected."
    elif over_limit(time.monotonic()):
        why = "The hourly limit for model calls is used up."
    else:
        try:
            # One try only: the reader waits at most this long, then has the rule-based note.
            text, label = await asyncio.wait_for(chat(facts.model_dump_json()), MODEL_WAIT_S)
            draft = parse(text)
            bad = problem(draft, facts)
            if not bad:
                return answer(draft, "model", label, "Teams, services and numbers were checked against the drill results.")
            why = f"The model's draft was thrown away: {bad}."
        except (TimeoutError, httpx.HTTPError):
            why = "The model did not answer in time or refused."
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            why = "The model's answer could not be read."
    return answer(by_rule(facts), "rules", "Written by fixed rules", why)
