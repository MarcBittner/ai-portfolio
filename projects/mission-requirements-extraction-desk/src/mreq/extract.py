"""Rules extractor and the verifier every model-proposed value has to pass."""

from __future__ import annotations

import re

NUM = r"(\d+(?:\.\d+)?)"

# key -> (label, unit, value regex, words the line must contain, words that disqualify it, question to ask)
FIELDS: dict[str, tuple] = {
    "payload_mass_kg": ("Payload mass", "kg", NUM + r"\s*kg\b", r"mass|weigh", None,
                        "What is the payload mass including harness, and is it measured or estimated?"),
    "payload_power_w": ("Orbit average power", "W", NUM + r"\s*W\b", r"power|draw", r"peak",
                        "What is the payload's orbit average power draw?"),
    "pointing_deg": ("Pointing accuracy", "deg", NUM + r"\s*deg(?:rees)?\b", r"pointing", None,
                     "How accurately must the spacecraft point the payload?"),
    "data_gb_per_day": ("Data volume", "GB/day", NUM + r"\s*GB\s*(?:per|/|a)\s*day", r".", None,
                        "How much data per day has to reach the ground?"),
    "orbit_altitude_km": ("Orbit altitude", "km", NUM + r"\s*km\b", r"orbit|altitude", None,
                          "What orbit altitude does the mission need?"),
    "design_life_years": ("Design life", "years", NUM + r"[\s-]*years?\b", r"life|operate|mission", None,
                          "How many years must the spacecraft operate?"),
}

HEDGE = re.compile(r"\b(about|approximately|approx|roughly|around|near|probably|expected|estimated|TBD|up to)\b|~", re.I)
RANGE = re.compile(NUM + r"\s*(?:to|-|–)\s*" + NUM)


class Rejected(Exception):
    pass


def lines(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"\n|(?<=[.?!])\s+", text) if s.strip()]


def mentions(key: str, line: str) -> list[dict]:
    _, _, value_re, need, skip, _ = FIELDS[key]
    if not re.search(need, line, re.I) or (skip and re.search(skip, line, re.I)):
        return []
    found = list(re.finditer(value_re, line, re.I))
    if not found:
        return []
    hedge = HEDGE.search(line)
    rng = RANGE.search(line)
    if rng:
        values, why = [float(rng.group(1)), float(rng.group(2))], "given as a range"
    else:
        values = [float(m.group(1)) for m in found]
        why = f'hedged with "{hedge.group(0)}"' if hedge else ""
    return [{"value": v, "why": why} for v in values]


def extract(docs: list[dict]) -> dict[str, dict]:
    out = {}
    for key, (label, unit, *_rest) in FIELDS.items():
        found = [dict(m, doc=d["id"], quote=line) for d in docs for line in lines(d["text"]) for m in mentions(key, line)]
        values = sorted({f["value"] for f in found})
        firm = sorted({f["value"] for f in found if not f["why"]})
        if not found:
            status, why = "missing", "no document states it"
        elif len(firm) > 1:
            status, why = "conflict", "documents state different values: " + " vs ".join(f"{v:g}" for v in firm)
        elif len(values) == 1 and firm:
            status, why = "confirmed", f"stated firmly in {len({f['doc'] for f in found})} document(s)"
        elif firm:
            status, why = "conflict", "a firm value and a vague one disagree"
        else:
            status, why = "unclear", sorted({f["why"] for f in found})[0]
        out[key] = {"key": key, "label": label, "unit": unit, "status": status, "why": why,
                    "value": firm[0] if status == "confirmed" else None, "candidates": values, "evidence": found}
    return out


def _squash(s: str) -> str:
    return " ".join(str(s).split()).lower()


def verify_claim(docs: list[dict], claim: dict) -> dict:
    """A proposed value counts only if its quote is really in the named document and the quote really says it."""
    if not isinstance(claim, dict) or claim.get("field") not in FIELDS:
        raise Rejected("unknown field")
    key = claim["field"]
    doc = next((d for d in docs if d["id"] == claim.get("doc")), None)
    if doc is None:
        raise Rejected(f"no document called {claim.get('doc')!r}")
    quote = str(claim.get("quote", "")).strip()
    if len(quote) < 8 or _squash(quote) not in _squash(doc["text"]):
        raise Rejected("the quote is not in that document")
    try:
        value = float(claim.get("value"))
    except (TypeError, ValueError):
        raise Rejected("the value is not a number") from None
    said = [float(m.group(1)) for m in re.finditer(FIELDS[key][2], quote, re.I)]
    rng = RANGE.search(quote)
    if rng and said:
        said.append(float(rng.group(1)))
    if value not in said:
        raise Rejected(f"the quote does not say {value:g} {FIELDS[key][1]}")
    if not mentions(key, quote):
        raise Rejected(f"the quoted line is not about {FIELDS[key][0].lower()}")
    return {"field": key, "value": value, "doc": doc["id"], "quote": quote}
