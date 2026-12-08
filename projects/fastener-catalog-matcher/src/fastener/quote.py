"""Pricing is code: unit price from the catalog, volume break by quantity, totals in cents."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

BREAKS = [(2000, Decimal("0.10")), (500, Decimal("0.05"))]


def discount(qty: int) -> Decimal:
    return next((d for q, d in BREAKS if qty >= q), Decimal(0))


def line_total(price: float, qty: int) -> dict:
    d = discount(qty)
    gross = Decimal(str(price)) * qty
    net = (gross * (1 - d)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {"discount_pct": int(d * 100), "total": float(net)}


def quote_total(totals: list[float]) -> float:
    return float(sum((Decimal(str(t)) for t in totals), Decimal(0)).quantize(Decimal("0.01"), ROUND_HALF_UP))
