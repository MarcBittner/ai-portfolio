"""Checks what a language model says a message contains. Nothing here trusts the model."""
import re

from .fields import FIELDS, INCH, MICRO_INCH
from .reader import NUM, normal, number

UNITS = {
    "thickness": {"µm": 1, "um": 1, "micron": 1, "microinch": MICRO_INCH, "麦": MICRO_INCH},
    "length": {"mm": 1, "cm": 10, "in": INCH, "inch": INCH}, "extender": {"mm": 1, "cm": 10, "in": INCH, "inch": INCH},
    "stone_size": {"mm": 1, "cm": 10}, "weight": {"g": 1}, "capacity": {"ml": 1}, "price": {"cny": 1},
    "moq": {"unit": 1}, "lead": {"day": 1, "days": 1, "week": 7, "weeks": 7},
}
STANCES = {"firm", "hedged", "refused", "question", "conditional"}


def check(msg: dict, r: dict) -> tuple[dict | None, str]:
    """Returns a claim, or None and the reason it was refused."""
    field, quote, value = str(r.get("field")), str(r.get("quote") or ""), r.get("value")
    if field not in FIELDS:
        return None, "field is not on the record"
    if not quote.strip() or quote not in msg["text"]:
        return None, "quote is not in the message"
    if r.get("stance") not in STANCES:
        return None, "no clear stance"
    if FIELDS[field]["kind"] == "enum":
        if value not in FIELDS[field]["options"]:
            return None, "value is not on the list"
    else:
        scale = UNITS[field].get(normal(str(r.get("unit") or "")).strip())
        if scale is None:
            return None, "unit is not one this field uses"
        found = {number(m["n"]) for m in re.finditer(NUM, normal(quote))}
        if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) not in found:
            return None, "number is not in the quote"
        value = float(value) * scale
    start = msg["text"].index(quote)
    return {"id": f"{msg['id']}:{field}:m{start}", "msg": msg["id"], "side": msg["side"], "field": field, "value": value, "bound": None,
                "delta": None, "note": None, "stance": r["stance"], "quote": quote, "start": start, "end": start + len(quote),
                "source": "model", "assent": True}, ""
