"""Monthly explainer: the model may phrase the figures, code verifies every number it used."""

from __future__ import annotations

import re
from datetime import date

from .ledger import dollars

_NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")
_ADVICE_WORDS = re.compile(
    r"\b(should|recommend\w*|advis\w+ you|consider (buying|selling)|will (rise|grow|fall)|"
    r"guarantee\w*|good time|buy more|sell)\b",
    re.I,
)

SYSTEM = (
    "Rewrite the draft in friendlier plain words. Keep every dollar amount and number exactly "
    "as written. Do not add any number, advice or prediction. Two or three sentences."
)


def tidy(text: str) -> str:
    """Drop a trailing sentence cut off by the token limit."""
    text = text.strip()
    if text.endswith((".", "!")):
        return text
    cut = max(text.rfind(". "), text.rfind("! "))
    return text[: cut + 1] if cut > 0 else text


def month_name(month: str) -> str:
    y, m = month.split("-")
    return date(int(y), int(m), 1).strftime("%B %Y")


def facts(f: dict) -> list[str]:
    out = [
        f"Month: {month_name(f['month'])}",
        f"Deposited: {dollars(f['deposited_cents'])}",
        f"Invested: {dollars(f['invested_cents'])} in {f['buy_count']} purchases",
        f"Dividends received: {dollars(f['dividends_cents'])}",
        f"Fees paid: {dollars(f['fees_cents'])}",
        f"Card spend: {dollars(f['card_spend_cents'])}, round-ups: {dollars(f['roundups_cents'])}",
        f"Largest spending category: {f['top_category']} ({dollars(f['top_category_cents'])})",
    ]
    if f["stale_connections"]:
        out.append(
            f"Warning: {f['stale_connections']} bank connection has not refreshed "
            f"({', '.join(f['stale_institutions'])}); figures may be incomplete"
        )
    return out


def template(f: dict) -> str:
    s = (
        f"In {month_name(f['month'])} you deposited {dollars(f['deposited_cents'])} and invested "
        f"{dollars(f['invested_cents'])} across {f['buy_count']} purchases. You received "
        f"{dollars(f['dividends_cents'])} in dividends and paid {dollars(f['fees_cents'])} in fees. "
        f"Card spend was {dollars(f['card_spend_cents'])} with {dollars(f['roundups_cents'])} in "
        f"round-ups; the largest category was {f['top_category']} at "
        f"{dollars(f['top_category_cents'])}."
    )
    if f["stale_connections"]:
        s += (
            f" {f['stale_connections']} bank connection ({', '.join(f['stale_institutions'])}) "
            "has not refreshed recently, so these figures may be incomplete."
        )
    return s


def _allowed(f: dict) -> set[float]:
    vals = {float(f["month"][:4]), float(f["buy_count"]), float(f["stale_connections"])}
    for k, v in f.items():
        if k.endswith("_cents"):
            vals.add(round(v / 100, 2))
    return vals


def validate(text: str, f: dict) -> tuple[bool, str]:
    """Every number must be one of the computed figures; no advice language; at least two figures."""
    if _ADVICE_WORDS.search(text):
        return False, "advice language"
    allowed = _allowed(f)
    used = 0
    for tok in _NUM.findall(text):
        v = round(float(tok.replace("$", "").replace(",", "").rstrip(".")), 2)
        if v not in allowed:
            return False, f"number {tok} is not a computed figure"
        if tok.startswith("$"):
            used += 1
    if used < 2:
        return False, "fewer than two figures cited"
    return True, ""
