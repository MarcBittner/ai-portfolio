"""Synthetic ledger: ordinary spend plus planted violations and look-alike decoys. Everything is invented."""

from __future__ import annotations

import random

from .policy import RESTRICTED, Rec

MERCHANTS = {
    "meals": ["Blue Door Bistro", "Corner Deli", "Harbor Grill", "Noodle House", "Sunrise Cafe"],
    "travel": ["Skyway Air", "Metro Cab", "Grandview Hotel", "Rail Express"],
    "software": ["CodeCloud", "DataPipe", "Notebook Pro", "SaaSly"],
    "office": ["Paper Depot", "Desk World", "Print Hub"],
}
AMOUNT = {"meals": (8, 70), "travel": (40, 240), "software": (9, 240), "office": (5, 200)}
DAYS = 60
EMPLOYEES = 120


def generate(seed: int = 7, n: int = 6000) -> list[Rec]:
    rng = random.Random(seed)
    emps = [f"emp-{i:03d}" for i in range(1, EMPLOYEES + 1)]
    rows: list[tuple[int, float, str, str, str, float, str]] = []

    def add(emp: str, day: int, merchant: str, cat: str, amount: float, memo: str = "") -> None:
        rows.append((day, rng.random(), emp, merchant, cat, round(amount, 2), memo))

    for _ in range(n):
        cat = rng.choice(list(MERCHANTS))
        lo, hi = AMOUNT[cat]
        add(rng.choice(emps), rng.randrange(DAYS), rng.choice(MERCHANTS[cat]), cat, rng.uniform(lo, hi) + rng.random() * 0.99)
    for _ in range(40):
        emp, day = rng.choice(emps), rng.randrange(DAYS - 3)
        cat = rng.choice(["meals", "travel", "office"])
        m, amt = rng.choice(MERCHANTS[cat]), round(rng.uniform(*AMOUNT[cat]), 2)
        add(emp, day, m, cat, amt)
        add(emp, day + rng.randrange(3), m, cat, amt)
    for _ in range(30):
        emp, day = rng.choice(emps), rng.randrange(DAYS)
        m = rng.choice(["Grandview Hotel", "Desk World", "CodeCloud"])
        cat = "travel" if m == "Grandview Hotel" else "office" if m == "Desk World" else "software"
        for _ in range(rng.choice([2, 2, 3])):
            add(emp, day, m, cat, rng.uniform(190, 260))
    for _ in range(30):
        add(rng.choice(emps), rng.randrange(DAYS), rng.choice(RESTRICTED), "other", rng.uniform(30, 300))
    for _ in range(30):
        add(rng.choice(emps), rng.randrange(DAYS), rng.choice(MERCHANTS["meals"]), "meals", rng.uniform(76, 190))
    for _ in range(40):
        add(rng.choice(emps), rng.randrange(DAYS), rng.choice(MERCHANTS["meals"]), "meals", rng.uniform(76, 190), "client dinner approved")
    for _ in range(40):
        emp, m, amt = rng.choice(emps), "SaaSly", round(rng.uniform(40, 120), 2)
        day = rng.randrange(DAYS - 31)
        add(emp, day, m, "software", amt, "monthly plan")
        add(emp, day + 30, m, "software", amt, "monthly plan")
    rows.sort(key=lambda r: (r[0], r[1]))
    return [Rec(f"R{i + 1:05d}", r[2], r[0], r[3], r[4], r[5], r[6]) for i, r in enumerate(rows)]
