"""The model writes the customer summary. Code decides whether the customer may see it."""

from __future__ import annotations

import json
import re

from . import llm

SYSTEM = (
    "You write the monthly reliability summary that a customer's factory operations lead will read. Use only the facts "
    "given. At most three short plain sentences. Name every commitment listed under missed or not_proven, using its exact "
    "name. Copy numbers exactly; do not compute or invent any number. Never say all commitments were met unless both "
    "lists are empty."
)

NUMBER = re.compile(r"(?<![A-Za-z\d])\d+(?:[.,]\d+)*")
ALL_MET = re.compile(r"\b(all|every)\b[^.]*\b(met|achieved|passed)\b|\bno (misses|missed)\b", re.I)


def _numbers(text: str) -> list[float]:
    out = []
    for token in NUMBER.findall(text):
        token = token.rstrip(".,")
        if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", token):
            token = token.replace(",", "")
        try:
            out.append(float(token))
        except ValueError:
            out.append(float("nan"))
    return out


def problems(text: str, facts: dict) -> list[str]:
    found = []
    known = set(_numbers(json.dumps(facts).replace(",", " , ")))
    for value in _numbers(text):
        if value not in known:
            found.append(f"the number {value:g} is not in the measurements")
    low = text.lower()
    open_items = facts["missed"] + facts["not_proven"]
    for item in open_items:
        # "Latency: part search" counts as named when the operation is named.
        short = item["name"].split(": ")[-1].split(" (")[0].lower()
        if short not in low:
            found.append(f"leaves out {item['name']}")
    if open_items and ALL_MET.search(text):
        found.append("says everything was met when it was not")
    return found


def template(f: dict) -> str:
    a = f["availability"]
    text = (f"Availability was {a['measured_pct']}% against a target of {a['target_pct']}%, with {a['downtime_min']} of "
            f"{a['allowed_min']} allowed downtime minutes used. {f['commitments_met']} of {f['commitments_total']} "
            "commitments were met.")
    if f["missed"]:
        text += " Missed: " + "; ".join(f"{x['name']} ({x['measured']}, target {x['target']})" for x in f["missed"]) + "."
    if f["not_proven"]:
        text += " Not proven: " + "; ".join(f"{x['name']} ({x['measured']})" for x in f["not_proven"]) + "."
    return text


def summary(facts: dict, visitor: str = "") -> dict:
    reply = llm.ask(SYSTEM, "Facts:\n" + json.dumps(facts, sort_keys=True), 180, visitor)
    if not reply["text"]:
        return {"text": template(facts), "source": "code", "label": reply["label"] + "; code wrote this summary",
                "rejected": None, "problems": []}
    text = reply["text"].strip()[:900]
    found = problems(text, facts)
    if found:
        return {"text": template(facts), "source": "code",
                "label": reply["label"] + "; its draft failed the check, so code wrote this summary",
                "rejected": text, "problems": found}
    return {"text": text, "source": "model", "label": reply["label"] + "; draft passed the check", "rejected": None,
            "problems": []}
