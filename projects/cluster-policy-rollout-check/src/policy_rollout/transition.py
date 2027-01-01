"""The rule to ship in between: it admits what the old rule admits and what the new rule admits."""

from typing import Any

from .rules import LIMITS, listed, number, same

OPEN = {"type": "unlimited", "isOptional": True}


def _may_be_left_out(rule: dict | None) -> bool:
    return rule is None or rule.get("type") in ("fixed", "forbidden") or rule.get("isOptional") is True


def _values(rule: dict) -> list | None:
    if rule.get("type") == "fixed":
        return [rule.get("value")]
    return listed(rule) if rule.get("type") == "allowlist" else None


def _bound(a: Any, b: Any, pick) -> Any:
    """The looser of two limits. A limit that is not there is the loosest."""
    return None if number(a) is None or number(b) is None else pick(a, b, key=number)


def widen(old: dict | None, new: dict | None) -> dict:
    if old is not None and old == new:
        return dict(new)
    if old is None or new is None:
        return dict(OPEN)
    optional = {"isOptional": True} if _may_be_left_out(old) or _may_be_left_out(new) else {}
    if "defaultValue" in new and new.get("type") in LIMITS:
        optional["defaultValue"] = new["defaultValue"]
    was, will = _values(old), _values(new)
    if was is not None and will is not None:
        return {"type": "allowlist", "values": will + [v for v in was if not any(same(v, w) for w in will)], **optional}
    if old.get("type") == new.get("type") == "range":
        low = _bound(old.get("minValue"), new.get("minValue"), min)
        high = _bound(old.get("maxValue"), new.get("maxValue"), max)
        limits = {k: v for k, v in (("minValue", low), ("maxValue", high)) if v is not None}
        return {"type": "range", **limits, **optional}
    return dict(OPEN)
