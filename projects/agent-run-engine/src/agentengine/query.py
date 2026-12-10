"""The agent's read path. The model proposes a filter; this module decides whether MongoDB ever sees it."""

from __future__ import annotations

import json
import re

from . import llm

FIELDS = {
    "status": {"open", "closed", "waiting"},
    "priority": {"low", "high", "urgent"},
    "region": {"east", "west", "europe"},
    "age_days": int,
}
OPERATORS = {"$eq", "$ne", "$gt", "$gte", "$lt", "$lte", "$in"}
GROUPS = ("priority", "region", "status")

SYSTEM = (
    "Turn the question into a database query. Reply with one line of JSON and nothing else. "
    "Fields: status(open|closed|waiting), priority(low|high|urgent), region(east|west|europe), age_days(number). "
    "Example question: closed low records in the west older than 3 days, by status. Example reply: "
    '{"filter":{"status":"closed","priority":"low","region":"west","age_days":{"$gt":3}},"group_by":"status"}'
)


class Rejected(ValueError):
    pass


def _value(field: str, value):
    allowed = FIELDS[field]
    if allowed is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise Rejected(f"{field} needs a whole number")
    elif not isinstance(value, str) or value.lower() not in allowed:
        raise Rejected(f"{value!r} is not a value of {field}")
    else:
        value = value.lower()
    return value


def validate(proposal) -> dict:
    if not isinstance(proposal, dict) or not isinstance(proposal.get("filter"), dict):
        raise Rejected("no filter object")
    clean = {}
    for field, cond in proposal["filter"].items():
        if field not in FIELDS:
            raise Rejected(f"field or operator {field!r} is not allowed")
        if not isinstance(cond, dict):
            clean[field] = _value(field, cond)
            continue
        if not cond:
            raise Rejected(f"empty condition on {field}")
        out = {}
        for op, value in cond.items():
            if op not in OPERATORS:
                raise Rejected(f"operator {op!r} is not allowed")
            if op == "$in":
                if not isinstance(value, list):
                    raise Rejected("$in needs a list")
                out[op] = [_value(field, v) for v in value]
            else:
                out[op] = _value(field, value)
        clean[field] = out
    group = proposal.get("group_by") or "priority"
    if group not in GROUPS:
        raise Rejected(f"cannot group by {group!r}")
    return {"filter": clean, "group_by": group}


def rules(question: str) -> dict:
    q = question.lower()
    flt: dict = {}
    for field in ("status", "priority", "region"):
        for word in sorted(FIELDS[field]):
            if re.search(rf"\b{word}\b", q):
                flt[field] = word
    if "europ" in q:
        flt["region"] = "europe"
    age = re.search(r"(?:older than|more than|over)\s+(\d+)\s+day", q)
    if age:
        flt["age_days"] = {"$gt": int(age.group(1))}
    group = next((g for g in GROUPS if f"by {g}" in q), "priority")
    return {"filter": flt, "group_by": group}


def plan(question: str, visitor: str = "") -> dict:
    """Returns a validated plan plus who wrote it."""
    baseline = rules(question)
    try:
        answer = llm.chat(SYSTEM, question, visitor=visitor, max_tokens=150, timeout=30)
    except llm.LLMUnavailable as exc:
        return {**baseline, "author": "rules", "note": f"model unavailable ({exc}); rules wrote the filter"}
    try:
        match = re.search(r"\{.*\}", answer.text, re.S)
        proposal = validate(json.loads(match.group(0) if match else ""))
        # A model that drops a condition the question states would silently widen the answer.
        missing = [f for f in baseline["filter"] if f not in proposal["filter"]]
        if missing:
            raise Rejected(f"left out {', '.join(missing)}")
    except (Rejected, ValueError) as exc:
        return {**baseline, "author": "rules", "note": f"{answer.label} proposal rejected: {str(exc)[:90]}"}
    return {**proposal, "author": answer.label, "note": f"proposed by {answer.label}, passed validation"}
