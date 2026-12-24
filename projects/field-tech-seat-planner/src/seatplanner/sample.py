"""Invented company: 20 offices, 8 field seats, ten weeks of on-site tickets from a fixed seed."""
import random
from datetime import date, timedelta
from functools import lru_cache

from .geo import CITIES
from .model import PLAYBOOK, Office, Seat

PEOPLE = {
    "Omaha": 410, "Des Moines": 120, "Sioux Falls": 45, "Tulsa": 120, "Oklahoma City": 40, "Springfield": 35,
    "St. Louis": 170, "Nashville": 135, "Chattanooga": 85, "Huntsville": 100, "Birmingham": 115, "Knoxville": 55,
    "Columbus": 220, "Cincinnati": 110, "Pittsburgh": 75, "Raleigh": 150, "Richmond": 65, "Sacramento": 180,
    "Boise": 50, "San Antonio": 140,
}
OFFICES = [Office(office=n, lat=CITIES[n.lower()][0], lon=CITIES[n.lower()][1], people=p) for n, p in PEOPLE.items()]
HOMES = ["Omaha", "Omaha", "Tulsa", "St. Louis", "Columbus", "Raleigh", "Sacramento", "San Antonio"]
TEAM = [Seat(seat=f"FT-{i:02d}", home=h, hours=28) for i, h in enumerate(HOMES, 1)]
LEAVER = "FT-03"

START, WEEKS = date(2026, 9, 14), 10
# category: (tickets per 100 people a week, typical minutes, share that stops someone from working)
HANDS = {
    "Conference room AV": (1.05, 50, 0.20), "Printer hardware": (1.00, 45, 0.10), "Badge reader": (0.35, 55, 0.15),
    "Network closet": (0.22, 95, 0.45), "Desk setup and moves": (1.50, 75, 0.05), "Laptop swap": (0.95, 65, 0.60),
    "Dock and monitor": (1.20, 30, 0.12),
}
WALKUPS = {
    "Outlook and Teams": (2.2, 25, 0.10), "Password and MFA": (1.8, 12, 0.35), "App install": (1.4, 25, 0.05),
    "SharePoint access": (1.0, 15, 0.05), "Print queue and driver": (1.1, 20, 0.05),
}
# Tulsa's technician is popular: people skip the help desk. Offices with no technician log few walk-ups.
TAPS = {"Tulsa": 2.8, "Omaha": 0.55}


@lru_cache(maxsize=1)
def tickets_csv() -> str:
    rng = random.Random(65)
    rows = []
    for o in OFFICES:
        taps = TAPS.get(o.office, 1.0) if o.office in HOMES else 0.12
        for kinds, factor in ((HANDS, 1.0), (WALKUPS, taps)):
            for category, (rate, minutes, stops) in kinds.items():
                expected = rate * o.people / 100 * WEEKS * factor
                for _ in range(int(expected + rng.random())):
                    day = START + timedelta(days=rng.randrange(WEEKS) * 7 + rng.randrange(5))
                    spent = max(5, round(minutes * rng.uniform(0.6, 1.5) / 5) * 5)
                    rows.append((day, o.office, category, "High" if rng.random() < stops else "Medium", spent))
    rows.sort()
    lines = ["ticket_id,office,category,opened,priority,worked,minutes"]
    lines += [f"INC-{i},{o},{c},{d},{p},on site,{m}" for i, (d, o, c, p, m) in enumerate(rows, 41001)]
    return "\n".join(lines) + "\n"


def sample() -> dict:
    return {"offices": [o.model_dump() for o in OFFICES], "team": [t.model_dump() for t in TEAM], "leaver": LEAVER,
            "playbook": PLAYBOOK}
