"""Fixed fictional data for a six-location restaurant group. Nothing is random."""
from __future__ import annotations

from datetime import date, timedelta

AS_OF = date(2026, 12, 8)
TOMORROW = date(2026, 12, 9)
DAYS = 35
WAGE_CENTS = 2300

DOW = {
    "grill": [0.80, 0.85, 0.95, 1.00, 1.25, 1.35, 1.05],
    "campus": [1.15, 1.20, 1.15, 1.10, 0.90, 0.35, 0.40],
    "hotel": [0.95, 0.95, 1.00, 1.05, 1.10, 1.10, 1.00],
    "mall": [0.80, 0.80, 0.90, 1.00, 1.20, 1.45, 1.20],
}

LOCATIONS = {
    "ballpark": {"name": "Ballpark Grill", "kind": "grill", "wed": 410, "drift": 0.0010, "cplh": 9.0,
                 "scheduled": 52.0, "on_hand": {"chicken": 38, "fries": 60, "lettuce": 14, "buns": 220}},
    "campus": {"name": "Campus Commons Cafe", "kind": "campus", "wed": 520, "drift": 0.0000, "cplh": 12.0,
               "scheduled": 47.0, "on_hand": {"chicken": 20, "fries": 30, "lettuce": 12, "buns": 150}},
    "harbor": {"name": "Harbor Hotel Bistro", "kind": "hotel", "wed": 260, "drift": 0.0015, "cplh": 7.5,
               "scheduled": 36.0, "on_hand": {"chicken": 18, "fries": 25, "lettuce": 8, "buns": 90}},
    "galleria": {"name": "Galleria Food Court Unit", "kind": "mall", "wed": 330, "drift": -0.0020,
                 "cplh": 10.0, "scheduled": 38.0, "on_hand": {"chicken": 30, "fries": 45, "lettuce": 10, "buns": 160}},
    "oakridge": {"name": "Oakridge Kitchen", "kind": "grill", "wed": 290, "drift": 0.0000, "cplh": 8.5,
                 "scheduled": 34.0, "on_hand": {"chicken": 24, "fries": 35, "lettuce": 9, "buns": 120}},
    "lakeside": {"name": "Lakeside Tap House", "kind": "grill", "wed": 240, "drift": 0.0008, "cplh": 8.0,
                 "scheduled": 33.0, "on_hand": {"chicken": 15, "fries": 28, "lettuce": 7, "buns": 95}},
}

# listed = what the events calendar says; true = what actually happened (used for history and the reveal)
EVENTS = [
    {"date": date(2026, 11, 22), "loc": "ballpark", "name": "home game", "listed": 0.25, "true": 0.30},
    {"date": date(2026, 12, 6), "loc": "ballpark", "name": "home game", "listed": 0.25, "true": 0.34},
    {"date": date(2026, 11, 28), "loc": "harbor", "name": "wedding block", "listed": 0.15, "true": 0.18},
    {"date": TOMORROW, "loc": "ballpark", "name": "home game, 7:10 pm", "listed": 0.25, "true": 0.31},
    {"date": TOMORROW, "loc": "campus", "name": "last day of classes", "listed": -0.10, "true": -0.19},
    {"date": TOMORROW, "loc": "harbor", "name": "conference, 400 guests", "listed": 0.20, "true": 0.22},
]

ITEMS = {
    "chicken": {"label": "chicken breast", "unit": "lb", "per_cover": 0.21, "case": 40},
    "fries": {"label": "frozen fries", "unit": "lb", "per_cover": 0.33, "case": 30},
    "lettuce": {"label": "romaine", "unit": "case", "per_cover": 0.018, "case": 1},
    "buns": {"label": "buns", "unit": "each", "per_cover": 0.62, "case": 60},
}


def _noise(i: int, j: int) -> float:
    x = (i * 7919 + j * 104729 + 12345) * 1103515245 % 2147483648
    return (((x >> 8) % 13) - 6) / 100.0


def event_factor(loc: str, d: date, key: str) -> float:
    return 1 + sum(e[key] for e in EVENTS if e["loc"] == loc and e["date"] == d)


def actual_covers(loc: str, d: date) -> int:
    L = LOCATIONS[loc]
    idx = list(LOCATIONS).index(loc)
    age = (d - AS_OF).days
    dow = DOW[L["kind"]]
    base = L["wed"] / dow[2] * dow[d.weekday()]
    return round(base * (1 + L["drift"] * age) * (1 + _noise(d.toordinal(), idx))
                 * event_factor(loc, d, "true"))


def history(loc: str) -> list[tuple[date, int]]:
    return [(AS_OF - timedelta(days=k), actual_covers(loc, AS_OF - timedelta(days=k)))
            for k in range(DAYS - 1, -1, -1)]


MENU_LOCS = list(LOCATIONS)

# vendor invoice for the week ending 2026-12-06
CONTRACT = {"chicken": 185, "fries": 92, "lettuce": 2850, "buns": 21}
AMENDMENTS = [{"item": "lettuce", "effective": date(2026, 12, 1), "cents": 3150,
               "note": "seasonal produce price schedule, signed 2026-11-20"}]
CREDITS = [{"inv": "INV-7716", "line": 2, "note": "credit memo CM-5502 for short delivery"}]
RECEIVED = {  # (invoice, line) -> quantity received at the door
    ("INV-7712", 1): 160, ("INV-7712", 2): 90, ("INV-7714", 1): 120, ("INV-7714", 2): 200,
    ("INV-7715", 1): 160, ("INV-7716", 1): 40, ("INV-7716", 2): 40, ("INV-7718", 1): 12,
    ("INV-7718", 2): 6, ("INV-7719", 1): 480, ("INV-7719", 2): 480,
}
INVOICE_LINES = [
    {"inv": "INV-7712", "line": 1, "loc": "ballpark", "item": "chicken", "qty": 160, "cents": 185, "date": date(2026, 12, 2)},
    {"inv": "INV-7712", "line": 2, "loc": "ballpark", "item": "fries", "qty": 90, "cents": 92, "date": date(2026, 12, 2)},
    {"inv": "INV-7714", "line": 1, "loc": "campus", "item": "chicken", "qty": 120, "cents": 210, "date": date(2026, 12, 3)},
    {"inv": "INV-7714", "line": 2, "loc": "campus", "item": "fries", "qty": 200, "cents": 92, "date": date(2026, 12, 3)},
    {"inv": "INV-7715", "line": 1, "loc": "harbor", "item": "chicken", "qty": 160, "cents": 185, "date": date(2026, 12, 4)},
    {"inv": "INV-7716", "line": 1, "loc": "galleria", "item": "chicken", "qty": 80, "cents": 185, "date": date(2026, 12, 4)},
    {"inv": "INV-7716", "line": 2, "loc": "galleria", "item": "fries", "qty": 90, "cents": 92, "date": date(2026, 12, 4)},
    {"inv": "INV-7717", "line": 1, "loc": "oakridge", "item": "chicken", "qty": 160, "cents": 185, "date": date(2026, 12, 4)},
    {"inv": "INV-7718", "line": 1, "loc": "lakeside", "item": "lettuce", "qty": 12, "cents": 3150, "date": date(2026, 12, 5)},
    {"inv": "INV-7718", "line": 2, "loc": "lakeside", "item": "lettuce", "qty": 6, "cents": 3500, "date": date(2026, 12, 5)},
    {"inv": "INV-7719", "line": 1, "loc": "oakridge", "item": "buns", "qty": 480, "cents": 21, "date": date(2026, 12, 5)},
    {"inv": "INV-7719", "line": 2, "loc": "oakridge", "item": "buns", "qty": 480, "cents": 21, "date": date(2026, 12, 5)},
]
# ground truth for the eval: (inv, line) -> kind of real problem
TRUTH = {("INV-7714", 1): "price", ("INV-7716", 1): "quantity", ("INV-7718", 2): "price",
         ("INV-7719", 2): "duplicate"}
