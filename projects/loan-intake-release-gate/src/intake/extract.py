"""Intake workflow versions and the check that every accepted value is on its own labelled line."""

from __future__ import annotations

import json
import re

from intake.documents import FIELDS

SHAPES = {
    "pay_frequency": r"weekly|biweekly|semi-monthly|monthly",
    "tax_year": r"20\d\d",
    "effective_date": r"\d{4}-\d{2}-\d{2}",
}
MONEY = r"\d{1,3}(?:,\d{3})*(?:\.\d{2})?"


def line_value(text: str, label: str, field: str) -> str | None:
    match = re.search(rf"^{re.escape(label)}:\s*(.+?)\s*$", text, re.MULTILINE)
    if match and re.fullmatch(SHAPES.get(field, MONEY), match.group(1)):
        return match.group(1)
    return None


def current(doc: dict) -> dict:
    """The version in production: reads the labelled line or abstains."""
    return {f: line_value(doc["text"], label, f) for f, label in FIELDS[doc["kind"]].items()}


# Stand-in for the tempting prompt change "never leave a field blank".
FALLBACK_LABEL = {
    "ytd_gross": "Net pay this period",
    "wages": "Box 3 social security wages",
    "ending_balance": "Beginning balance",
    "largest_deposit": "Total deposits",
    "appraised_value": "Contract price",
}


def fill_every_field(doc: dict) -> dict:
    out = current(doc)
    for field, value in out.items():
        if value is None and field in FALLBACK_LABEL:
            out[field] = line_value(doc["text"], FALLBACK_LABEL[field], field)
    return out


# Stand-in for a cost-saving change to a smaller context: only the first four lines are read.
def short_context(doc: dict) -> dict:
    return current({**doc, "text": "\n".join(doc["text"].split("\n")[:4])})


VERSIONS = {
    "fill-every-field": {"title": "Prompt change: never leave a field blank", "run": fill_every_field,
                         "pitch": "Fewer files go to a person, so the dashboard looks better."},
    "short-context": {"title": "Cost change: send only the top of each page", "run": short_context,
                      "pitch": "Cuts model spend per document."},
    "line-anchored": {"title": "Refactor: read the labelled line, else abstain", "run": current,
                      "pitch": "No behaviour change intended."},
}


def prompt_for(doc: dict) -> tuple[str, str]:
    keys = ", ".join(f'"{f}" (the line "{label}")' for f, label in FIELDS[doc["kind"]].items())
    system = ("You read one loan document. Reply with JSON only. Copy each value exactly as printed after its label. "
              "Use null when the labelled line is missing or has no value.")
    return system, f"Keys: {keys}\n\nDocument:\n{doc['text']}"


def parse_reply(text: str, doc: dict) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict) or not set(FIELDS[doc["kind"]]) & set(data):
        return None
    return {f: None if data.get(f) in (None, "", "null") else str(data[f]).strip() for f in FIELDS[doc["kind"]]}


def verify(doc: dict, proposal: dict) -> list[dict]:
    rows = []
    for field, label in FIELDS[doc["kind"]].items():
        said = proposal.get(field)
        printed = line_value(doc["text"], label, field)
        if said is None:
            status, why = "to-person", "no value proposed; a processor reads the page"
        elif said == printed:
            status, why = "accepted", f'matches the "{label}" line'
        else:
            status, why = "blocked", f'"{label}" line does not say {said}'
        rows.append({"field": field, "proposed": said, "status": status, "why": why})
    return rows
