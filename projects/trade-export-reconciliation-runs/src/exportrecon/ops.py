"""The fixed catalogue of cleaning operations. A mapping may only name these, so a
model's proposal is data to validate, never code to run."""

from __future__ import annotations

import re
from datetime import datetime

FIELDS = ("trade_id", "trade_date", "symbol", "side", "quantity", "price")


def _number(s: str) -> float | None:
    s = s.strip().replace("$", "").replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
    try:
        v = abs(float(s))
    except ValueError:
        return None
    return v if v > 0 and v != float("inf") else None


def _date(fmt: str):
    def parse(s: str) -> str | None:
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except ValueError:
            return None
    return parse


def _digits(s: str) -> str | None:
    d = re.sub(r"\D", "", s)
    return str(int(d)) if d else None


def _symbol(s: str) -> str | None:
    s = s.strip().upper().split(".")[0]
    return s if re.fullmatch(r"[A-Z]{1,8}", s) else None


def _side(s: str) -> str | None:
    return {"B": "BUY", "BUY": "BUY", "S": "SELL", "SELL": "SELL"}.get(s.strip().upper())


def _cents(s: str) -> float | None:
    v = _number(s)
    return None if v is None else v / 100


OPS = {
    "digits": _digits,
    "date_iso": _date("%Y-%m-%d"),
    "date_mdy": _date("%m/%d/%Y"),
    "date_dmy_dot": _date("%d.%m.%y"),
    "symbol": _symbol,
    "side": _side,
    "number": _number,
    "cents": _cents,
}

ALLOWED = {
    "trade_id": ("digits",),
    "trade_date": ("date_iso", "date_mdy", "date_dmy_dot"),
    "symbol": ("symbol",),
    "side": ("side",),
    "quantity": ("number",),
    "price": ("number", "cents"),
}
