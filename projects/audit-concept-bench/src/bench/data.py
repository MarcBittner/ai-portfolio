"""Made-up commercial claim lines from a fixed seed, with the chart review answer for each planted case."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

PAYERS = ["North Health", "Southline"]
PLANS = ["PPO", "HMO", "Self-funded"]
NAMES = {
    "80053": "Comprehensive metabolic panel",
    "80048": "Basic metabolic panel",
    "82947": "Glucose test",
    "36415": "Blood draw",
    "85025": "Complete blood count",
    "93000": "Electrocardiogram",
    "97110": "Therapeutic exercise, 15 min",
    "97140": "Manual therapy, 15 min",
    "29881": "Knee arthroscopy",
    "99213": "Office visit, level 3",
    "99214": "Office visit, level 4",
    "99215": "Office visit, level 5",
    "DRG 871": "Sepsis with major complication",
}
PRICE = {
    "80053": 38.0, "80048": 30.0, "82947": 14.0, "36415": 9.0, "85025": 22.0, "93000": 41.0, "97110": 34.0,
    "97140": 31.0, "29881": 2450.0, "99213": 96.0, "99214": 138.0, "99215": 205.0, "DRG 871": 14200.0,
}
DRG_872 = 8100.0
LAST_TUNING_DAY = date(2026, 6, 30)


@dataclass
class Line:
    id: str
    member: str
    provider: str
    payer: str
    plan: str
    day: date
    code: str
    paid: float
    mod: str = ""
    units: int = 1
    note: str = ""
    facts: dict = field(default_factory=dict)


@dataclass
class Claims:
    lines: list[Line]
    errors: dict[str, set[str]]


def generate(seed: int = 7) -> Claims:
    rng = random.Random(seed)
    lines: list[Line] = []
    errors: dict[str, set[str]] = {k: set() for k in ("unbundled_labs", "duplicates", "therapy_units", "postop_visits", "sepsis_drg")}
    members = [0]

    def new_member() -> str:
        members[0] += 1
        return f"M{members[0]:04d}"

    def add(member, provider, payer, plan, day, code, mod="", units=1, note="", paid=None, **facts) -> Line:
        paid = round(PRICE[code] * units, 2) if paid is None else paid
        line = Line(f"L{len(lines) + 1:05d}", member, provider, payer, plan, day, code, paid, mod, units, note, facts)
        lines.append(line)
        return line

    def who(prefix: str, count: int, payer=None, plan=None):
        return (
            new_member(),
            f"{prefix} {rng.randrange(1, count + 1):02d}",
            payer or rng.choice(PAYERS),
            plan or rng.choice(PLANS),
            date(2026, 1, 1) + timedelta(days=rng.randrange(0, 270)),
        )

    def labs(n, part, mod, error, note, payer=None, plan=None):
        for _ in range(n):
            m, p, pay, pl, d = who("Lab", 6, payer, plan)
            if part == "82947" and error and (pay, pl) == ("Southline", "HMO"):
                pl = "PPO"
            add(m, p, pay, pl, d, "80053", note="Panel drawn 08:10.")
            line = add(m, p, pay, pl, d, part, mod=mod, note=note)
            if error:
                errors["unbundled_labs"].add(line.id)

    labs(46, "80048", "", True, "One specimen on file, 08:10.")
    labs(20, "82947", "", True, "One specimen on file, 08:10.")
    labs(9, "80048", "59", True, "Modifier 59 attached. One specimen on file, 08:10.")
    labs(26, "80048", "59", False, "Second specimen 15:40, ordered for a new symptom.")
    labs(14, "82947", "", False, "Glucose billed beside the panel.", "Southline", "HMO")
    labs(5, "80048", "", False, "Second specimen 16:05 after medication change; no modifier sent.")

    def pair(n, code, mod, error, note):
        for _ in range(n):
            m, p, pay, pl, d = who("Clinic", 8)
            add(m, p, pay, pl, d, code, note="First service of the day.")
            line = add(m, p, pay, pl, d, code, mod=mod, note=note)
            if error:
                errors["duplicates"].add(line.id)

    for code in ("93000", "85025"):
        pair(21, code, "", True, "Record shows one service.")
        pair(9, code, "76" if code == "93000" else "91", False, "Record shows a repeat later the same day.")
    pair(6, "93000", "76", True, "Modifier 76 attached. Record shows one tracing.")
    pair(5, "85025", "", False, "Two samples in the record; no repeat modifier sent.")

    def therapy(n, units, supported, note, plan=None):
        for _ in range(n):
            m, p, pay, pl, d = who("Therapy", 7, plan=plan or rng.choice(PLANS[:2]))
            u = rng.choice(units)
            s = min(u, rng.choice(supported))
            line = add(m, p, pay, pl, d, "97110", units=u, note=f"{note} Timed minutes support {s} units.", supported=s)
            if u > s:
                errors["therapy_units"].add(line.id)

    therapy(170, [1, 2, 2, 3, 3, 4], [4], "Routine session.")
    therapy(34, [6, 7, 8], [3, 4], "Session note is a copy of the prior visit.")
    therapy(9, [5], [3, 4], "Short note.")
    therapy(14, [5, 6], [6], "Long post-surgical session.")
    therapy(16, [6, 7, 8], [8], "Extended session with prior authorization.", "Self-funded")

    def knee(n, days, mod, error, note):
        for _ in range(n):
            m, p, pay, pl, d = who("Ortho", 5)
            after = rng.randrange(*days)
            d = date(2026, 1, 1) + timedelta(days=rng.randrange(0, 273 - after))
            add(m, p, pay, pl, d, "29881", note="Surgery with a 90 day follow-up period.")
            line = add(m, p, pay, pl, d + timedelta(days=after), "99213", mod=mod, note=note)
            if error:
                errors["postop_visits"].add(line.id)

    knee(26, (2, 15), "", True, "Wound check of the operated knee.")
    knee(22, (15, 88), "", True, "Follow-up on the operated knee.")
    knee(14, (10, 85), "24", False, "Visit for an unrelated shoulder complaint.")
    knee(5, (10, 85), "", False, "Visit for a chest infection; no modifier sent.")
    knee(18, (95, 110), "", False, "Knee pain months after surgery, outside the period.")

    def sepsis(n, los, organ, lactate, error, note):
        for _ in range(n):
            m, p, pay, pl, d = who("Hospital", 4)
            days = rng.randrange(*los)
            value = round(rng.uniform(*lactate), 1)
            line = add(m, p, pay, pl, d, "DRG 871", note=f"{note} Stay {days} days, lactate {value}.", los=days, organ=organ)
            if error:
                errors["sepsis_drg"].add(line.id)

    sepsis(27, (1, 4), False, (0.7, 1.8), True, "No organ dysfunction documented.")
    sepsis(6, (4, 7), False, (0.8, 1.9), True, "Fever resolved day 1. No organ dysfunction documented.")
    sepsis(11, (1, 4), True, (2.4, 5.5), False, "Acute kidney injury documented.")
    sepsis(4, (1, 3), False, (1.2, 1.9), False, "Transferred for surgery; major complication confirmed by the receiving site.")
    sepsis(38, (4, 12), True, (2.2, 6.0), False, "Respiratory failure documented.")

    visit_codes = ["99213", "99214", "99215"]
    for i in range(1, 9):
        weights = [10, 22, 68] if i == 3 else [55, 35, 10]
        for _ in range(60):
            m, p, pay, pl, d = who("Clinic", 8)
            add(m, f"Clinic {i:02d}", pay, pl, d, rng.choices(visit_codes, weights)[0], note="Office visit.")
    for _ in range(260):
        m, p, pay, pl, d = who("Lab", 6)
        add(m, p, pay, pl, d, "80053", note="Panel drawn 08:10.")
        add(m, p, pay, pl, d, "36415", note="One venipuncture.")
    return Claims(lines, errors)
