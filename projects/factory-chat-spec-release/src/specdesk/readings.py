"""Checks what a language model says a message contains. Nothing here trusts the model."""
import re

from .fields import FIELDS, INCH, MICRO_INCH, t
from .reader import MOST, NUM, normal, number

UNITS = {
    "thickness": {"µm": 1, "um": 1, "micron": 1, "microinch": MICRO_INCH, "麦": MICRO_INCH},
    "length": {"mm": 1, "cm": 10, "in": INCH, "inch": INCH}, "extender": {"mm": 1, "cm": 10, "in": INCH, "inch": INCH},
    "stone_size": {"mm": 1, "cm": 10}, "weight": {"g": 1}, "capacity": {"ml": 1}, "price": {"cny": 1},
    "moq": {"unit": 1}, "lead": {"day": 1, "days": 1, "week": 7, "weeks": 7},
}
STANCES = {"firm", "hedged", "refused", "question", "conditional"}


def check(msg: dict, r: dict) -> tuple[dict | None, dict | None]:
    """Returns a claim, or None and the reason it was refused."""
    field, quote, value = str(r.get("field")), str(r.get("quote") or ""), r.get("value")
    if field not in FIELDS:
        return None, t("field is not on the record", "记录里没有这个项目")
    if not quote.strip() or quote not in msg["text"]:
        return None, t("quote is not in the message", "引用的话不在消息里")
    if str(r.get("stance")) not in STANCES:
        return None, t("no clear stance", "态度不明")
    if FIELDS[field]["kind"] == "enum":
        if not isinstance(value, str) or value not in FIELDS[field]["options"]:
            return None, t("value is not on the list", "数值不在选项里")
    else:
        scale = UNITS[field].get(normal(str(r.get("unit") or "")).strip())
        if scale is None:
            return None, t("unit is not one this field uses", "单位不适用于此项目")
        found = {number(m["n"]) for m in re.finditer(NUM, normal(quote))}
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= MOST or float(value) not in found:
            return None, t("number is not in the quote", "数字不在引用的话里")
        value = float(value) * scale
    start = msg["text"].index(quote)
    return {"id": f"{msg['id']}:{field}:m{start}", "msg": msg["id"], "side": msg["side"], "field": field, "value": value, "bound": None,
                "delta": None, "note": None, "stance": r["stance"], "quote": quote, "start": start, "end": start + len(quote),
                "source": "model", "assent": True}, None
