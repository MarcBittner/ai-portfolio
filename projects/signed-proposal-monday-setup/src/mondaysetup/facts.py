"""The recorded answers, and the check that each fact stands in the proposal it is said to come from."""

import json
import re
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
WORDS = {1: "first", 2: "second", 3: "three", 12: "twelve"}
ORDINALS = {1: "first", 2: "second", 3: "third", 4: "fourth"}


def load_proposal(proposal_id: str) -> str:
    return (DATA / "proposals" / f"{proposal_id}.txt").read_text()


def flat(text: str) -> str:
    return " ".join(text.split())


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def number_in(value, quote: str) -> bool:
    if not isinstance(value, int | float):
        return False
    forms = [f"{value:,.2f}", f"{value:g}"]
    if value == int(value):
        forms += [f"{int(value):,}", str(int(value))]
    if value in WORDS:
        forms.append(WORDS[value])
    return any(re.search(rf"(?<![\d,.]){re.escape(f)}(?![\d]|[,.]\d)", quote) for f in forms)


def _readable(key: str, value, quote: str) -> bool:
    """Whether the value can be read in the sentence, so a right sentence cannot carry a wrong figure."""
    try:
        if key in ("client_name", "client_contact"):
            return value in quote
        if key == "start_date":
            return long_date(value) in quote
        if key == "term":
            if value["kind"] == "calendar_months":
                return number_in(value["months"], quote)
            year, month = value["month"].split("-")
            return f"{date(int(year), int(month), 1):%B} {year}" in quote
        if key == "invoice_day":
            return ORDINALS.get(value, f"{value}") in quote
        if key == "setup_second_invoice":
            return ORDINALS.get(value, f"{value}") in quote
        if key == "discount":
            percent = value["percent"]
            return (percent is None or number_in(percent, quote)) and (value["months"] == 3 and "quarter" in quote)
        if key == "price_rise":
            return ("three" if value["percent"] == 3 else f"{value['percent']:g}") in quote and long_date(
                value["priced_on"]
            ) in quote
        if key == "hours":
            return number_in(value["included"], quote) and (value["rate"] is None or number_in(value["rate"], quote))
        if key == "team":
            return value["name"] in quote
        if key == "wider_access":
            return value["person"] in quote and value["folder"].removesuffix(" folder") in quote
        return number_in(value, quote)
    except (KeyError, TypeError, ValueError):
        return False


def verify(facts: dict, text: str) -> dict:
    """Keeps a fact only when its sentence is in the proposal letter for letter (line breaks aside)."""
    source = flat(text)

    def holds(key, fact):
        quote = fact.get("quote") if isinstance(fact, dict) else None
        if not quote or fact.get("value") is None or flat(quote) not in source:
            return False
        return _readable(key, fact["value"], flat(quote))

    checked = {}
    for key, fact in facts.items():
        if isinstance(fact, list):
            checked[key] = [item for item in fact if holds(key, item)]
        else:
            checked[key] = fact if holds(key, fact) else None
    return checked


def load_facts(proposal_id: str) -> dict:
    recorded = json.loads((DATA / "recorded" / f"{proposal_id}.json").read_text())
    return verify(recorded, load_proposal(proposal_id))
