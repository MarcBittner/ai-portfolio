"""Synthetic distribution center. Quantities are cases; day 0 is today, a Monday."""

import hashlib
from dataclasses import dataclass

HISTORY_DAYS = 42
FUTURE_DAYS = 14
WEEKDAY = (0.9, 0.85, 0.95, 1.0, 1.2, 1.25, 0.85)


@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    words: tuple[str, ...]
    supplier: str
    base: float
    shelf_days: int
    lead_days: int
    on_hand: int
    inbound: int
    count_age_hours: int = 6
    recent_shift: float = 1.0
    promo: float = 1.0
    stockout_days: tuple[int, ...] = ()


ITEMS = (
    Item("STRAW", "Strawberries 8x1 lb", ("strawberry", "strawberries"), "Coastline Berry",
         120, 6, 2, 220, 90, recent_shift=1.45),
    Item("ROMA", "Romaine hearts 12 ct", ("romaine",), "Valley Greens",
         90, 3, 2, 120, 60, recent_shift=0.6),
    Item("AVOC", "Hass avocados 48 ct", ("avocado", "avocados"), "Sierra Fruit",
         110, 8, 3, 380, 140, promo=1.4),
    Item("RASP", "Raspberries 12x6 oz", ("raspberry", "raspberries"), "Coastline Berry",
         40, 4, 2, 210, 80),
    Item("SPIN", "Baby spinach 4x1 lb", ("spinach",), "Valley Greens",
         70, 7, 2, 160, 60, count_age_hours=52),
    Item("CORN", "Sweet corn 48 ct", ("corn",), "Delta Farms",
         60, 5, 2, 100, 40, stockout_days=(-18, -17, -11, -10, -4)),
    Item("BANA", "Bananas 40 lb", ("banana", "bananas"), "Port Tropical",
         200, 7, 3, 420, 200),
    Item("GALA", "Gala apples 40 lb", ("apple", "apples", "gala"), "Northridge Orchards",
         65, 30, 4, 230, 120),
    Item("TOMR", "Roma tomatoes 25 lb", ("tomato", "tomatoes"), "Delta Farms",
         80, 10, 2, 150, 90),
    Item("CUKE", "Cucumbers 36 ct", ("cucumber", "cucumbers"), "Delta Farms",
         55, 10, 2, 105, 60),
)
BY_SKU = {i.sku: i for i in ITEMS}


def _noise(sku: str, day: int) -> float:
    h = hashlib.sha256(f"{sku}:{day}".encode()).digest()[0]
    return 0.93 + 0.14 * h / 255


def weekday_factor(day: int) -> float:
    return WEEKDAY[day % 7]


def shipped(item: Item, day: int) -> int:
    """Cases shipped to stores on a past day; a stockout day shows what was left, not demand."""
    shift = item.recent_shift if day >= -7 else 1.0
    q = item.base * shift * weekday_factor(day) * _noise(item.sku, day)
    return round(q * 0.25 if day in item.stockout_days else q)


def history(item: Item) -> list[tuple[int, int]]:
    return [(d, shipped(item, d)) for d in range(-HISTORY_DAYS, 0)]


def actual_demand(item: Item, day: int) -> int:
    """What stores go on to order. Hidden from the forecast; used to score decisions."""
    promo = item.promo if day < 7 else 1.0
    return round(item.base * item.recent_shift * promo * weekday_factor(day)
                 * _noise(item.sku, day + 1000))
