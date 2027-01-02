"""The made-up company: 30 shows in two halls, a background crowd and the hand-written rows."""
import csv
import json
import random
from datetime import date, datetime, timedelta
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
SHOW_ON_SCREEN = "S27"
TODAY = date(2027, 1, 4)
LINE_COLUMNS = ("line_id", "order_no", "guest_no", "name", "email", "phone", "show_id", "seat", "price_type",
                "tickets", "bought_at", "status")

FIRST = ("Alba", "Bram", "Cato", "Dina", "Elio", "Fenna", "Gil", "Hedi", "Ivo", "Jette", "Kian", "Lotte",
         "Milo", "Nia", "Odo", "Pim", "Rhea", "Sten", "Tilde", "Una")
LAST = ("Achter", "Bosque", "Carrow", "Delft", "Engel", "Farrow", "Grove", "Hollis", "Iver", "Jorn", "Keel",
        "Lund", "Moss", "Nord", "Orrin", "Pike", "Reed")


def _read(name):
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


@cache
def requests():
    return json.loads((DATA / "requests.json").read_text())


@cache
def held_out():
    return json.loads((DATA / "held_out.json").read_text())


def request(number):
    return next(r for r in requests() + held_out() if r["no"] == number)


def shows():
    return [{"show_id": f"S{n:02d}", "show_day": date(2026, 6, 13) + timedelta(weeks=n - 1),
             "hall": "North Hall" if n % 2 else "South Hall", "kind": "live game" if n % 3 == 0 else "film"}
            for n in range(1, 31)]


def _crowd():
    rng = random.Random(27)
    number = 0
    for show in shows():
        for price in ("full", "reduced", "free"):
            for tickets in (1, 2, 3, 4):
                for _ in range(5 if price != "free" or tickets < 3 else 0):
                    number += 1
                    guest = rng.randrange(420)
                    name = f"{FIRST[guest % len(FIRST)]} {LAST[guest % len(LAST)]}"
                    early = rng.choice((28, 28, 21, 14, 7, 3))
                    bought = datetime.combine(show["show_day"] - timedelta(days=early), datetime.min.time())
                    yield {"line_id": f"B{number:05d}", "order_no": f"B-{10000 + number}",
                           "guest_no": f"G-{3000 + guest}", "name": name, "email": f"guest{guest}@example.net",
                           "phone": "", "show_id": show["show_id"], "seat": f"R{rng.randrange(1, 30)}",
                           "price_type": price, "tickets": tickets,
                           "bought_at": bought + timedelta(minutes=rng.randrange(480, 1320)),
                           "status": "ok"}
    # Tickets for the show on the screen went on sale on one day, so many orders share that day.
    for extra in range(6):
        number += 1
        yield {"line_id": f"B{number:05d}", "order_no": f"B-{10000 + number}", "guest_no": f"G-{3420 + extra}",
               "name": f"{FIRST[extra]} {LAST[-1 - extra]}", "email": f"guest{420 + extra}@example.net", "phone": "",
               "show_id": SHOW_ON_SCREEN, "seat": f"R{extra + 1}", "price_type": "full", "tickets": 2,
               "bought_at": datetime(2026, 11, 14, 9, extra * 7), "status": "ok"}


def lines():
    hand = [dict(r, tickets=int(r["tickets"]), bought_at=datetime.fromisoformat(r["bought_at"]))
            for r in _read("hand_lines.csv")]
    return hand + list(_crowd())


def notes():
    return _read("notes.csv")


def followups():
    return _read("followups.csv")
