"""Trainer note: the model writes it, code checks every id and number in it against the computed facts."""

from __future__ import annotations

import re

from . import llm
from .diagnose import ID_RE, known_ids

SYSTEM = ("You write one short note for a cloud trainer who is recording a console walkthrough. Two sentences at most, plain words. "
          "Only use ids, names and numbers from the FACTS. Rephrase the TEACHING POINT in your own words and end with one habit. Do not start with the word Lesson or Habit.")


def facts(rec: dict) -> str:
    bad = [c for c in rec["checks"] if not c["ok"]]
    return f"Problem: {rec['title']}. Failed: " + "; ".join(f"{c['title']} ({c['detail']})" for c in bad) + f". Fix: {'; '.join(rec['ops'])}. TEACHING POINT: {rec['lesson']}"


def offline(rec: dict) -> str:
    if rec["root_cause"] == "none":
        return "Every check passes, so there is nothing to change. Record it as a healthy control: the same walk finds no fault and writes no steps."
    return f"{rec['lesson']} {rec['avoid']}"


def check(text: str, rec: dict, account: dict) -> str:
    allowed_ids = known_ids(account)
    for m in ID_RE.findall(text):
        if m not in allowed_ids:
            return f"invented id {m}"
    allowed_nums = set(re.findall(r"\d+", facts(rec)))
    for n in re.findall(r"\d+", text):
        if n not in allowed_nums:
            return f"invented number {n}"
    return ""


_cache: dict[str, dict] = {}


def trainer_note(rec: dict, account: dict, visitor: str = "") -> dict:
    if rec["id"] in _cache:
        return _cache[rec["id"]]
    base = {"text": offline(rec), "tier": "offline", "label": "computed text, no model", "model": "", "rejected": ""}
    if not llm.configured() or rec["root_cause"] == "none":
        return base
    a = llm.chat(SYSTEM, "FACTS: " + facts(rec), visitor=visitor, max_tokens=70)
    if not a.text:
        return {**base, "label": f"model unavailable ({a.label}); computed text shown"}
    why = check(a.text, rec, account)
    if why:
        return {**base, "tier": "offline", "label": f"model text rejected ({why}); computed text shown", "rejected": a.text}
    out = {"text": a.text, "tier": a.tier, "label": a.label, "model": a.model, "rejected": ""}
    _cache[rec["id"]] = out
    return out
