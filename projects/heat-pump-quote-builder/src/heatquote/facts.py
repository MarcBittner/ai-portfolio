"""The home facts a quote needs, and the offline reader that pulls them out of site-visit notes."""
from __future__ import annotations

import re

CITIES = {"Redwood City": 20, "San Jose": 21, "Oakland": 19, "San Francisco": 18, "Livermore": 24}
PANELS = (60, 100, 125, 150, 200, 400)

FIELDS = {
    "city": {"label": "City", "options": list(CITIES), "default": "Redwood City"},
    "sqft": {"label": "Heated area (sq ft)", "range": (300, 8000), "default": None},
    "year_built": {"label": "Year built", "range": (1850, 2030), "default": 1970},
    "panel_amps": {"label": "Electrical panel (amps)", "options": list(PANELS), "default": None},
    "ducts": {"label": "Ductwork", "options": ["good", "leaky", "none"], "default": None},
    "insulation": {"label": "Insulation", "options": ["poor", "average", "good"], "default": "average"},
    "heat_now": {"label": "Heats with today", "options": ["gas", "electric resistance", "nothing"], "default": "gas"},
}
REQUIRED = [k for k, f in FIELDS.items() if f["default"] is None]

_PATTERNS: dict[str, list[tuple[str, object]]] = {
    "city": [(rf"\b{c}\b", c) for c in CITIES],
    "sqft": [(r"\b(\d{1,2},?\d{3}|\d{3})\s*(?:sq\.?\s*(?:ft|feet)|square\s*f(?:ee|oo)t|sf)\b", int)],
    "year_built": [(r"\b(?:built(?:\s+in)?|from|circa)\s+((?:18|19|20)\d\d)\b", int), (r"\b((?:19|20)\d\d)\s+(?:house|home|build|bungalow|ranch|craftsman)\b", int)],
    "panel_amps": [(r"\b(60|100|125|150|200|400)[\s-]*(?:amps?\b|a\b)", int)],
    "ducts": [
        (r"\b(?:no (?:existing )?duct(?:s|work)?|ductless|without ducts)\b", "none"),
        (r"\bduct(?:s|work)?\b[^.\n]{0,50}\b(?:leak\w*|torn|crushed|disconnected|bad shape|patched)\b|\b(?:leaky|leaking|torn|old) duct\w*", "leaky"),
        (r"\bduct(?:s|work)?\b[^.\n]{0,50}\b(?:good|fine|sealed|new|solid|great)\b|\b(?:good|new|sealed) duct\w*", "good"),
    ],
    "insulation": [
        (r"\b(?:no|poor|little|thin|barely any) (?:attic |wall )?insulation\b|\binsulation\b[^.,;\n]{0,30}\b(?:poor|thin|missing|none)\b|\bdrafty\b|\bsingle[- ]pane\b", "poor"),
        (r"\b(?:new|good|fresh|upgraded|R-?(?:38|49)) (?:attic |wall )?insulation\b|\binsulation\b[^.,;\n]{0,30}\b(?:good|new|redone|upgraded)\b", "good"),
        (r"\b(?:average|okay|ok|decent) insulation\b|\binsulation\b[^.,;\n]{0,30}\b(?:average|okay|ok|decent)\b", "average"),
    ],
    "heat_now": [
        (r"\bgas (?:furnace|wall heater|heat\w*)\b|\bfurnace runs on gas\b", "gas"),
        (r"\b(?:electric (?:baseboards?|resistance|heaters?)|baseboard heat\w*)\b", "electric resistance"),
        (r"\bno (?:heat|heating)(?: system)?\b", "nothing"),
    ],
}


def _sentence(text: str, start: int, end: int) -> str:
    left = max(text.rfind(c, 0, start) for c in ".!?\n") + 1
    rights = [i for i in (text.find(c, end) for c in ".!?\n") if i != -1]
    return text[left : (min(rights) + 1 if rights else len(text))].strip()


def read_offline(notes: str) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for key, patterns in _PATTERNS.items():
        for pattern, value in patterns:
            m = re.search(pattern, notes, re.I)
            if not m:
                continue
            v = int(m.group(1).replace(",", "")) if value is int else value
            if valid(key, v):
                found[key] = {"value": v, "quote": _sentence(notes, m.start(), m.end())}
                break
    return found


def valid(key: str, value: object) -> bool:
    f = FIELDS.get(key)
    if f is None or isinstance(value, bool):
        return False
    if "options" in f:
        return value in f["options"]
    lo, hi = f["range"]
    return isinstance(value, int) and lo <= value <= hi
