"""Declarative extractors. A new clause type is one Extractor entry: patterns, model instruction, fields."""

import json
import re
from dataclasses import dataclass

from .data import MONTHS

MONEY = r"\$(?P<rate>[\d,]+(?:\.\d\d)?)"


@dataclass(frozen=True)
class Extractor:
    kind: str
    pattern: str
    ask: str
    fields: tuple[str, ...]


EXTRACTORS = {
    e.kind: e
    for e in [
        Extractor("base", rf"contracted rate for .+? is {MONEY}", "the contracted rate", ("rate",)),
        Extractor(
            "amend",
            rf"effective (?P<effective>\d{{4}}-\d\d-\d\d), the rate .+? revised to {MONEY}",
            "the new rate and the date it starts (YYYY-MM-DD)",
            ("rate", "effective"),
        ),
        Extractor(
            "exception",
            rf"^Exception: if .+? the rate .+? is {MONEY}",
            "the rate that applies in the special case",
            ("rate",),
        ),
        Extractor(
            "tier",
            rf"orders of at least (?P<min_qty>\d+) units .+? priced at {MONEY}",
            "the discounted rate and the minimum quantity",
            ("rate", "min_qty"),
        ),
    ]
}

SYSTEM = "You extract contract terms. Reply with one JSON object only, no prose."


def number(v) -> float:
    return float(str(v).replace("$", "").replace(",", ""))


def by_rules(kind: str, text: str) -> dict | None:
    m = re.search(EXTRACTORS[kind].pattern, text, re.I)
    if not m:
        return None
    g = m.groupdict()
    out: dict = {"rate": number(g["rate"])}
    if "effective" in g:
        out["effective"] = g["effective"]
    if "min_qty" in g:
        out["min_qty"] = int(g["min_qty"])
    return out


def prompt(kind: str, text: str) -> str:
    e = EXTRACTORS[kind]
    keys = ", ".join(f'"{f}"' for f in e.fields)
    return f"Clause: {text}\nExtract {e.ask}. JSON keys: {keys}."


def grounded(kind: str, text: str, raw: str) -> tuple[dict | None, str]:
    """Accept a model reading only if every value can be found in the clause itself."""
    m = re.search(r"\{.*?\}", raw, re.S)
    if not m:
        return None, "no JSON object in the reply"
    try:
        got = json.loads(m.group(0))
        rate = number(got["rate"])
        amounts = [number(a) for a in re.findall(r"\$[\d,]+(?:\.\d\d)?", text)]
        if rate not in amounts:
            return None, f"rate {rate} is not an amount written in the clause"
        out: dict = {"rate": rate}
        fields = EXTRACTORS[kind].fields
        if "min_qty" in fields:
            qty = int(number(got["min_qty"]))
            if str(qty) not in re.findall(r"\d+", re.sub(r"\$[\d,.]+", "", text)):
                return None, f"minimum quantity {qty} is not written in the clause"
            out["min_qty"] = qty
        if "effective" in fields:
            eff = str(got["effective"])
            y, mo, _ = eff.split("-")
            if y not in text or not (eff in text or MONTHS[int(mo) - 1] in text):
                return None, f"date {eff} does not match the clause"
            out["effective"] = eff
        return out, "every value found in the clause"
    except (KeyError, ValueError, TypeError, IndexError):
        return None, "reply is missing a field or has a malformed value"
