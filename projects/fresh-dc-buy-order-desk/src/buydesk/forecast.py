"""Forecast, order proposal and flags. Pure arithmetic: no model output reaches a number here."""

import math
from dataclasses import dataclass
from statistics import fmean, pstdev

from .data import BY_SKU, Item, history, weekday_factor

REVIEW_DAYS = 2
SERVICE_Z = 1.3
DRIFT = 0.2
STALE_HOURS = 36


@dataclass(frozen=True)
class Adjust:
    demand_pct: int = 0
    delay_days: int = 0
    on_hand: int | None = None


def _level(item: Item, days: int, skip_stockouts: bool) -> list[float]:
    return [q / weekday_factor(d) for d, q in history(item)[-days:]
            if not (skip_stockouts and d in item.stockout_days)]


def demand(level: float, start: int, days: int, promo: float = 1.0) -> float:
    return math.fsum(level * weekday_factor(d) * (promo if d < 7 else 1.0)
                     for d in range(start, start + days))


def propose(sku: str, adjust: Adjust = Adjust(), off: frozenset[str] = frozenset()) -> dict:
    item = BY_SKU[sku]
    skip = "stockout_exclusion" not in off
    month = _level(item, 28, skip)
    level = fmean(month) * (1 + adjust.demand_pct / 100)
    recent = fmean(_level(item, 7, skip))
    lead = item.lead_days + adjust.delay_days
    cover = lead + REVIEW_DAYS
    on_hand = item.on_hand if adjust.on_hand is None else adjust.on_hand
    position = on_hand + item.inbound
    need = demand(level, 0, cover, item.promo)
    # spread of the older weeks only, so a recent jump shows up as a flag instead of hiding in stock
    safety = SERVICE_Z * pstdev(month[:-7]) * math.sqrt(cover)
    order = max(0, math.ceil(need + safety - position))
    sellable = math.floor(demand(level, 0, lead + item.shelf_days, item.promo))
    capped = min(order, max(0, sellable - position))
    before_truck = demand(level, 0, lead, item.promo)

    flags = []

    def flag(code: str, level_: str, text: str) -> None:
        flags.append({"code": code, "level": level_, "text": text})

    stale = item.count_age_hours > STALE_HOURS and adjust.on_hand is None
    if stale and "stale_count_hold" not in off:
        flag("stale_count", "hold",
             f"Inventory count is {item.count_age_hours} hours old. Confirm it before ordering.")
    drift = recent * (1 + adjust.demand_pct / 100) / level - 1 if adjust.demand_pct == 0 else 0.0
    at_recent = max(0, math.ceil(demand(recent, 0, cover, item.promo) + safety - position))
    if abs(drift) >= DRIFT and "sell_through_check" not in off:
        way = "above" if drift > 0 else "below"
        flag("sell_through", "review",
             f"Last 7 days ran {abs(drift):.0%} {way} the 4-week forecast. "
             f"At the recent rate the order would be {at_recent}, not {capped}.")
    if position > sellable:
        flag("waste", "review",
             f"{position - sellable} cases already on hand or inbound will not sell within "
             f"the {item.shelf_days}-day shelf life. Order nothing and move stock.")
    elif capped < order:
        flag("waste", "review",
             f"Cut from {order} to {capped} so cases sell within the "
             f"{item.shelf_days}-day shelf life.")
    if on_hand + (item.inbound if adjust.delay_days == 0 else 0) < before_truck:
        flag("short", "review",
             f"Stores need about {before_truck:.0f} cases before a new order lands. "
             "Expect to run short; check substitutes or a spot buy.")
    if item.promo > 1:
        flag("promo", "review",
             f"Promotion this week: forecast raised {item.promo - 1:.0%}. Confirm it is still on.")
    if item.stockout_days and skip:
        flag("stockouts", "info",
             f"{len(item.stockout_days)} out-of-stock days left out of the forecast, "
             "so past shortages do not shrink the next order.")

    status = "hold" if any(f["level"] == "hold" for f in flags) else (
        "review" if any(f["level"] == "review" for f in flags) else "ok")
    return {
        "sku": sku, "name": item.name, "supplier": item.supplier, "on_hand": on_hand,
        "inbound": item.inbound, "lead_days": lead, "shelf_days": item.shelf_days,
        "forecast_per_day": round(level), "recent_per_day": round(recent),
        "proposed": capped, "at_recent_rate": at_recent, "sellable_limit": sellable,
        "flags": flags, "status": status,
        "math": f"{need:.0f} needed over {cover} days + {safety:.0f} safety "
                f"- {on_hand} on hand - {item.inbound} inbound",
        "history": [q for _, q in history(item)[-28:]],
    }


def outcome(sku: str, qty: int, delay_days: int = 0) -> dict:
    """Plays the order against what stores then asked for. Short: unmet cases until the next
    order can land. Waste: stock still unsold when its shelf life runs out."""
    from .data import actual_demand

    item = BY_SKU[sku]
    lead = item.lead_days + delay_days
    stock, short = item.on_hand, 0
    for day in range(lead + REVIEW_DAYS):
        if day == (1 + delay_days):
            stock += item.inbound
        if day == lead:
            stock += qty
        want = actual_demand(item, day)
        sold = min(stock, want)
        stock -= sold
        short += want - sold
    later = sum(actual_demand(item, d)
                for d in range(lead + REVIEW_DAYS, lead + item.shelf_days))
    return {"short": short, "waste": max(0, stock - later)}
