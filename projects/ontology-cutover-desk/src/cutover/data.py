"""Invented exports from three systems, with the faults a real migration meets."""
import random
from datetime import date, timedelta

AS_OF = date(2026, 12, 1)
UNITS = ["A Company", "B Company", "HHC"]
NAMES = ["Ames", "Barrow", "Castell", "Dunmore", "Ellery", "Farrow", "Galloway", "Hadley", "Iverson", "Jessop",
         "Kestrel", "Lomax", "Merritt", "Norwood", "Oakes"]
RANKS = ["SGT", "SSG", "SPC"]
KINDS = [("Night vision goggle", "SENSITIVE"), ("Handheld radio", "SENSITIVE"), ("GPS receiver", "SENSITIVE"),
         ("Generator 10 kW", "STANDARD"), ("Water trailer", "STANDARD"), ("Field laptop", "STANDARD")]

LEGACY_RULES = [
    ("Overdue", '=IF(C2="SENSITIVE", ASOF-G2>30, ASOF-G2>365)',
     "Sensitive items are inventoried every 30 days, the rest once a year."),
    ("On hand receipt", '=COUNTIFS(F:F, holder, H:H, "<>TURNED IN")', "Turned-in items no longer count."),
    ("Deadline report", '=FILTER(WO, (WO[priority]="DEADLINE") * (WO[closed]=""))',
     "Only open deadline faults take an item out of service."),
]


def holders() -> list[dict]:
    return [{"holder_id": f"H{100 + i}", "name": f"{RANKS[i % 3]} {n}", "unit": UNITS[i % 3]}
            for i, n in enumerate(NAMES)]


def exports(seed: int = 7) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    people = holders()
    items = []
    for i in range(72):
        name, cat = KINDS[i % len(KINDS)]
        who = people[(i * 7) % len(people)]
        age = rng.choice([3, 9, 18, 25, 44, 61]) if cat == "SENSITIVE" else rng.choice([20, 90, 200, 300, 340, 400])
        seen = AS_OF - timedelta(days=age)
        items.append({"serial": f"SN-{4100 + i}", "nomenclature": name, "category": cat, "unit": who["unit"],
                      "holder": who["holder_id"], "last_inventory": seen.isoformat(), "condition": "SERVICEABLE"})
    for i in (5, 22, 40, 57):
        items[i]["condition"] = "TURNED IN"
    for i in (8, 31, 50, 64):
        items[i]["condition"] = "DAMAGED"
    for i in (2, 27, 45):
        items[i]["holder"] = " " + items[i]["holder"].lower()
    for i in (12, 33):
        d = date.fromisoformat(items[i]["last_inventory"])
        items[i]["last_inventory"] = d.strftime("%d-%b-%y")
    items[19]["last_inventory"] = "see clipboard"
    items[36]["holder"] = "H999"
    items.append({**items[13], "last_inventory": (AS_OF - timedelta(days=200)).isoformat()})
    orders = []
    for n, (i, priority, closed, age) in enumerate([
            (8, "DEADLINE", "", 26), (31, "ROUTINE", "", 8), (3, "DEADLINE", "", 6), (16, "ROUTINE", "", 40),
            (24, "DEADLINE", "2026-11-20", 30), (43, "ROUTINE", "", 3), (55, "DEADLINE", "", 19),
            (60, "ROUTINE", "2026-11-02", 45), (900, "ROUTINE", "", 11)]):
        orders.append({"order_id": f"WO-{700 + n}", "serial": f"SN-{4100 + i}", "priority": priority,
                       "opened": (AS_OF - timedelta(days=age)).isoformat(), "closed": closed})
    return {"property_book": items, "roster": people, "maintenance": orders}
