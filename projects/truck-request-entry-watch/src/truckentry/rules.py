"""What the agent may enter alone under the client's rule, and what that rule costs and lets through."""

import hashlib
from datetime import date
from math import comb
from typing import Literal

from pydantic import BaseModel, Field

from . import vin as vins
from .data import shown
from .forms import FIELD_NAMES, FIELDS

# Made-up working times of this made-up client.
MINUTES_PER_EXCEPTION = 10
MINUTES_PER_CHECK = 4
MINUTES_BY_HAND = 10
SAME_IN_SUM = "B, K, S and 2 count the same in that sum, so one read for another passes."
CLIENT_LIMIT = 0.02


class Rule(BaseModel):
    value_limit: int = Field(150_000, ge=0, le=10_000_000)
    confirm: tuple[Literal["vin", "year_make", "policy"], ...] = Field(("policy",), max_length=3)
    check_per_100: int = Field(5, ge=0, le=100)


def draw(request_id: str) -> int:
    """A fixed random number from 0 to 99 per request, so the same rule gives the same result."""
    return int(hashlib.sha256(request_id.encode()).hexdigest()[:8], 16) % 100


def _closest(number: str, known) -> str | None:
    if not number or len(number) != 17:
        return None
    best = min(known, key=lambda k: sum(a != b for a, b in zip(k, number, strict=True)))
    return best if sum(a != b for a, b in zip(best, number, strict=True)) <= 2 else None


def _option(field: str, value, source: str) -> dict:
    return {"value": value, "label": f"{shown(field, value)} ({source})"}


def judge(item: dict, reading: dict, rule: Rule, world: dict) -> list[dict]:
    """The reasons this request goes to a person. No reasons: the agent enters it alone."""
    got, out = reading["values"], {}
    page = "request"

    def flag(field, why, question, *options):
        entry = out.setdefault(field, {"field": field, "name": FIELD_NAMES[field], "why": [], "question": question,
                                       "options": []})
        entry["why"].append(why)
        for option in options:
            if field == "vin" and not vins.is_valid(option["value"] or ""):
                continue
            if option["value"] is not None and option["value"] not in [o["value"] for o in entry["options"]]:
                entry["options"].append(option)

    for field in FIELDS:
        if field in reading["unproven"]:
            flag(field, "The words the model quoted from the letter do not hold this value.",
                 f"What does the letter say for the {FIELD_NAMES[field].lower()}?",
                 _option(field, got[field], "the model's reading"))
        elif got[field] is None:
            flag(field, f"The {page} does not give it.", f"Ask the broker: what is the {FIELD_NAMES[field].lower()}?")

    number = got["vin"]
    vehicle = world["vehicles"].get(number)
    near = _closest(number, world["vehicles"]) if number and not vehicle else None
    asked = "Which vehicle number is right?"
    if number and not vins.is_valid(number):
        flag("vin", "Its check digit (a sum over the other 16 characters) does not come out.", asked,
             _option("vin", number, "on the request"), _option("vin", near, "in the vehicle list"))
    if number and "vin" in rule.confirm and not vehicle:
        why = "The vehicle list does not have it."
        if hidden_from_sum(number, near):
            why += f" Its check digit still comes out: {SAME_IN_SUM}"
        flag("vin", why, asked,
             _option("vin", number, "on the request"), _option("vin", near, "in the vehicle list"))

    if "year_make" in rule.confirm and number:
        listed = vehicle or world["vehicles"].get(near)
        if listed:
            for field in ("year", "make"):
                if got[field] is not None and got[field] != listed[field]:
                    flag(field, f"The vehicle list says {listed[field]}.",
                         f"Which {FIELD_NAMES[field].lower()} is right?",
                         _option(field, got[field], "on the request"), _option(field, listed[field], "vehicle list"))
        else:
            flag("vin", "Make and year cannot be confirmed: the vehicle list does not have this number.", asked,
                 _option("vin", number, "on the request"))

    if "policy" in rule.confirm and got["policy"] and got["company"]:
        holder = world["policies"].get(got["policy"])
        if holder is None or holder.casefold() != got["company"].casefold():
            theirs = next((p for p, c in world["policies"].items() if c.casefold() == got["company"].casefold()), None)
            why = "The policy list has no such policy." if holder is None else f"That policy belongs to {holder}."
            flag("policy", why, "Which policy is it?",
                 _option("policy", got["policy"], "on the request"), _option("policy", theirs, "policy list"))

    if got["value"] is not None and got["value"] > rule.value_limit:
        flag("value", f"It is above the insurer's limit of ${rule.value_limit:,}.", "Is this value right?",
             _option("value", got["value"], "on the request"))

    if got["start_date"]:
        gap = (date.fromisoformat(got["start_date"]) - date.fromisoformat(item["received"])).days
        if not -30 <= gap <= 120:
            flag("start_date", "It is more than 30 days before or 120 days after the day the request came.",
                 "Is this start date right?", _option("start_date", got["start_date"], "on the request"))
    return [out[f] for f in FIELDS if f in out]


def hidden_from_sum(number: str | None, right: str | None) -> bool:
    """True when two numbers differ only in characters the check digit's sum cannot tell apart."""
    if not number or not right or len(number) != len(right) or number == right:
        return False
    return all(a == b or vins.same_weight(a, b) for a, b in zip(number, right, strict=True))


def differs(fields: dict, right: dict) -> list[str]:
    def norm(value):
        return value.casefold() if isinstance(value, str) else value

    return [f for f in FIELDS if norm(fields[f]) != norm(right[f])]


def typed_value(field: str, text: str):
    """A person's answer, checked before it is entered. Raises ValueError with words for the page."""
    text = text.strip()
    if field in ("value", "year"):
        digits = text.replace("$", "").replace(",", "")
        if not (digits.isascii() and digits.isdigit()) or len(digits) > 8:
            raise ValueError("Type a whole number.")
        return int(digits)
    if field == "start_date":
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            raise ValueError("Type the date as year-month-day, for example 2026-11-30.") from None
    if not text or len(text) > 40:
        raise ValueError("Type 1 to 40 characters.")
    if field == "vin":
        text = text.upper()
        if not vins.is_valid(text):
            raise ValueError("That vehicle number's check digit does not come out.")
    return text


def further_cases(past: list, readings: dict, rule: Rule, world: dict, decisions: list) -> list[tuple[dict, dict]]:
    """A person's decision on every flagged field of a request makes it one more case with that answer as right."""
    answers: dict[str, dict] = {}
    for d in decisions:
        answers.setdefault(d["id"], {})[d["field"]] = typed_value(d["field"], d["value"])
    out = []
    for item in past:
        given = answers.get(item["id"])
        if not given:
            continue
        reading = readings[item["id"]]
        flagged = [r["field"] for r in judge(item, reading, rule, world)]
        if all(f in given for f in flagged):
            out.append((item, reading["values"] | given))
    return out


def figures(world: dict, readings: dict, rule: Rule, decisions: list = ()) -> dict:
    cases = [(item, item["right"]) for item in world["past"]]
    added = further_cases(world["past"], readings, rule, world, list(decisions))
    alone = person = wrong = checked = 0
    wrong_ids = []
    for item, right in cases + added:
        if judge(item, readings[item["id"]], rule, world):
            person += 1
            continue
        alone += 1
        checked += draw(item["id"]) < rule.check_per_100
        if differs(readings[item["id"]]["values"], right):
            wrong += 1
            wrong_ids.append(item["id"])
    minutes = person * MINUTES_PER_EXCEPTION + checked * MINUTES_PER_CHECK
    return {"cases": alone + person, "added": len(added), "alone": alone, "person": person, "wrong": wrong,
            "wrong_ids": wrong_ids, "checked": checked, "hours": round(minutes / 60, 1),
            "hours_by_hand": round((alone + person) * MINUTES_BY_HAND / 60, 1)}


def upper_bound(wrong: int, seen: int, sure: float = 0.95) -> float:
    """Exact one-sided binomial (Clopper-Pearson) upper limit of the share wrong."""
    if seen == 0 or wrong >= seen:
        return 1.0
    low, high = wrong / seen, 1.0
    for _ in range(50):
        p = (low + high) / 2
        at_most = sum(comb(seen, i) * p**i * (1 - p) ** (seen - i) for i in range(wrong + 1))
        low, high = (p, high) if at_most > 1 - sure else (low, p)
    return high


def more_needed(wrong: int, seen: int, limit: float) -> int:
    """How many more checked entries, none of them wrong, before the limit can be promised."""
    low, high = 0, 1
    while upper_bound(wrong, seen + high) > limit:
        high *= 2
    while low < high:
        mid = (low + high) // 2
        low, high = (low, mid) if upper_bound(wrong, seen + mid) <= limit else (mid + 1, high)
    return low
