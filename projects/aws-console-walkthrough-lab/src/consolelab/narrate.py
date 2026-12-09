"""Trainer note: the model writes it, code checks every id and number in it against the computed facts."""

from __future__ import annotations

import re

from . import llm
from .diagnose import ID_RE, known_ids

SYSTEM = ("You write one short note for a cloud trainer who is recording a console walkthrough. Two sentences at most, plain words. "
          "Only use ids, names and numbers from the FACTS, copied exactly. Rephrase the TEACHING POINT in your own words and end with one habit. "
          "Start with a word, not a number. Do not write labels such as Fix, Lesson or Habit.")

STRAY_RE = re.compile(r"^\s*\d+[.):]?\s+(?=[A-Z])|(?<=[.!?] )\d+\s+(?=[A-Z])")
LABEL_RE = re.compile(r"(^|(?<=[.!?] ))(?:(?:Word|Rephrased|Trainer note|Train|Learn|Fix|Lesson|Habit):|(?:Understood|Understand)[.,:])\s*")


def facts(rec: dict) -> str:
    bad = [c for c in rec["checks"] if not c["ok"]]
    return "\n".join([f"Problem: {rec['title']}",
                      "Failed: " + "; ".join(f"{c['title']} ({c['detail']})" for c in bad),
                      f"Fix: {'; '.join(rec['ops'])}",
                      f"TEACHING POINT: {rec['lesson']}"])


def clean(text: str) -> str:
    """The small model drops bare counters in front of sentences; they are not claims."""
    text = LABEL_RE.sub(r"\1", STRAY_RE.sub("", text.split("Trainer note:")[-1].strip())).strip()
    return text[:1].upper() + text[1:]


def offline(rec: dict) -> str:
    if rec["root_cause"] == "none":
        return "Every check passes, so there is nothing to change. Record it as a healthy control: the same walk finds no fault and writes no steps."
    return f"{rec['lesson']} {rec['avoid']}"


def check(text: str, rec: dict, account: dict) -> str:
    allowed_ids = known_ids(account) | set(ID_RE.findall(facts(rec)))
    for m in ID_RE.findall(text):
        if m not in allowed_ids:
            return f"invented id {m}"
    allowed_nums = set(re.findall(r"\d+", facts(rec)))
    for n in re.findall(r"\d+", text):
        if n not in allowed_nums:
            return f"invented number {n}"
    if rec["kind"] == "public_bucket_audit" and re.search(r"\b(turn(ing)? off|disabl)", text, re.I):
        return "says to switch the guard off, the computed fix turns it on"
    if rec["root_cause"] == "nacl_deny" and re.search(r"\b(lower|renumber|bypass|add)", text, re.I):
        return "changes rule numbers or adds a rule, the computed fix deletes the deny"
    return ""


_cache: dict[str, dict] = {}


def trainer_note(rec: dict, account: dict, visitor: str = "") -> dict:
    if rec["id"] in _cache:
        return _cache[rec["id"]]
    base = {"text": offline(rec), "tier": "offline", "label": "computed text, no model", "model": "", "rejected": ""}
    if not llm.configured() or rec["root_cause"] == "none":
        return base
    a = llm.chat(SYSTEM, f"FACTS:\n{facts(rec)}\n\nTrainer note:", visitor=visitor, max_tokens=70)
    if not a.text:
        return {**base, "label": f"model unavailable ({a.label}); computed text shown"}
    text = clean(a.text)
    why = check(text, rec, account) if text else "no sentence"
    if why:
        return {**base, "tier": "offline", "label": f"model text rejected ({why}); computed text shown", "rejected": a.text}
    out = {"text": text, "tier": a.tier, "label": a.label, "model": a.model, "rejected": ""}
    _cache[rec["id"]] = out
    return out
