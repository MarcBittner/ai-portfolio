"""Merchant profile from a free-text email. Rules read what is spelled out; a model may fill what is not,
but only with a quote that appears in the email."""

from __future__ import annotations

import re

PLATFORMS = ("shopify", "bigcommerce", "custom")
CAPTURES = ("immediate", "on_ship")
GATEWAYS = {
    "shopify payments": "shopify_payments", "stripe": "stripe", "braintree": "braintree",
    "authorize.net": "authorizenet", "adyen": "adyen", "paypal": "paypal",
}
_PLATFORM_RULES = (
    ("shopify", r"\bshopify\b"),
    ("bigcommerce", r"\bbigcommerce\b|\bbig commerce\b"),
    ("custom", r"\bcustom (cart|checkout|storefront|build)\b|\bour own (cart|checkout)\b"),
)
_CAPTURE_RULES = (
    ("on_ship", r"capture (on|at|when) ship|charge (on|at|when) ship|when it ships|at shipment|authorize now"),
    ("immediate", r"charge (right away|immediately|at checkout)|capture immediately|immediate capture"),
)
_RECURRING = r"subscription|recurring|every \d+ days|monthly|auto-?ship|replenish"
_SPLIT = r"split|partial|hsa (card )?plus|remaining (balance )?(on|with) (a |another )?card|part of the order"


def _find(text: str, rules) -> tuple[str, str] | None:
    for value, pat in rules:
        m = re.search(pat, text, re.I)
        if m:
            return value, m.group(0)
    return None


def from_rules(text: str) -> dict:
    gateway = next(((g, k) for k, g in GATEWAYS.items() if k in text.lower()), None)
    plat, cap = _find(text, _PLATFORM_RULES), _find(text, _CAPTURE_RULES)
    rec, spl = re.search(_RECURRING, text, re.I), re.search(_SPLIT, text, re.I)
    return {
        "platform": {"value": plat[0] if plat else "unknown", "evidence": plat[1] if plat else "", "source": "rules" if plat else ""},
        "gateway": {"value": gateway[0] if gateway else "unknown", "evidence": gateway[1] if gateway else "", "source": "rules" if gateway else ""},
        "capture": {"value": cap[0] if cap else "unknown", "evidence": cap[1] if cap else "", "source": "rules" if cap else ""},
        "recurring": {"value": bool(rec), "evidence": rec.group(0) if rec else "", "source": "rules"},
        "split_tender": {"value": bool(spl), "evidence": spl.group(0) if spl else "", "source": "rules"},
    }


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


def merge_model(profile: dict, text: str, answer: dict | None) -> dict:
    """Apply a model answer to unknown fields only, and only when its quote is in the email."""
    if not answer:
        return profile
    for field, allowed in (("platform", PLATFORMS), ("capture", CAPTURES)):
        value, quote = answer.get(field), str(answer.get(f"{field}_quote", ""))
        if (profile[field]["value"] == "unknown" and value in allowed and 3 <= len(quote) <= 120
                and _norm(quote) in _norm(text)):
            profile[field] = {"value": value, "evidence": quote, "source": "model"}
    return profile


def unknown_fields(profile: dict) -> list[str]:
    return [k for k in ("platform", "gateway", "capture") if profile[k]["value"] == "unknown"]
