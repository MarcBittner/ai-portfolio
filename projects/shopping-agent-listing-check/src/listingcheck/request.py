"""Turns the shopper's sentence into limits. The page shows them as fields, so the shopper can correct them."""
import re
from datetime import date

from .facts import COLOURS

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def parse(text: str, today: date) -> dict:
    t = text.lower().replace("’", "'").replace("″", '"').replace("”", '"')
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)

    def number(pattern: str) -> float | None:
        m = re.search(pattern, t)
        return float(m[1]) if m else None

    height = number(r"(\d{2,3}(?:\.\d+)?)\s*cm")
    feet = re.search(r"\b(\d)\s*(?:'|ft|feet)\s*(\d{1,2})?", t)
    if height is None and feet:
        height = round(int(feet[1]) * 30.48 + int(feet[2] or 0) * 2.54)
    weight = number(r"(\d{2,3}(?:\.\d+)?)\s*(?:kg|kilo)")
    pounds = number(r"(\d{2,3}(?:\.\d+)?)\s*(?:lbs?|pounds)\b")
    if weight is None and pounds:
        weight = round(pounds * 0.4536)
    most = number(r"(?:under|below|max(?:imum)?|up to|at most|less than|budget(?: of)?)\s*(?:of\s*)?\$?\s*(\d+(?:\.\d+)?)(?![\d.]|\s*(?:cm|kg|kilo|lb|pound|ft|feet|'|day|week))")
    if most is None:
        most = number(r"\$\s*(\d+(?:\.\d+)?)")
    by = None
    when = re.search(rf"\b({'|'.join(m[:3] for m in MONTHS)})[a-z]*\.?\s+(\d{{1,2}})\b", t)
    turned = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({'|'.join(m[:3] for m in MONTHS)})[a-z]*\b", t)
    figures = re.search(r"\b(?:by|before)\s+(\d{1,2})/(\d{1,2})\b", t)  # month first, as in the US
    if when or turned or figures:
        name, day = when.groups() if when else (turned[2], turned[1]) if turned else (None, figures[2])
        month = next(i for i, m in enumerate(MONTHS, 1) if m.startswith(name)) if name else int(figures[1])
        try:
            by = date(today.year, month, int(day))
            by = by if by >= today else by.replace(year=today.year + 1)
        except ValueError:
            by = None
    dry = re.search(r"waterproof|rain ?proof|keeps? (?:the )?rain out", t) is not None
    dry = dry and not re.search(r"(?:not|n't|no) (?:need|have) to be waterproof|not (?:necessarily )?waterproof", t)
    return {"height": height, "weight": weight, "colour": next((c for c in COLOURS if re.search(rf"\b{c}\b", t)), None),
            "most": most, "by": by, "waterproof": dry,
            "no_down": re.search(r"(?:no|without|allergic to|allergy to|not) (?:any )?(?:goose |duck )?(?:down|feathers?)\b", t) is not None,
            "returns": re.search(r"\breturn(?:s|able|ed)?\b|send (?:it )?back", t) is not None
            and not re.search(r"(?:not|n't|no) (?:need|have|want)[^.]*return", t)}
