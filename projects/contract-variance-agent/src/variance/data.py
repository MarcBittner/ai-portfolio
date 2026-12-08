"""Synthetic health system: clauses the agent reads, and the generating terms it is scored on."""

import random
from dataclasses import dataclass, field

AREAS = {"managed_care": "Managed care", "supply_chain": "Supply chain", "pharmacy": "Pharmacy"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September"]

CATALOG = {
    "managed_care": [
        ("MC-470", "major joint replacement", 14200),
        ("MC-291", "heart failure admission", 9100),
        ("MC-871", "sepsis admission", 12800),
        ("MC-194", "pneumonia admission", 7300),
    ],
    "supply_chain": [
        ("SC-STAPLER", "powered surgical stapler", 412),
        ("SC-IVSET", "IV administration set", 18),
        ("SC-STENT", "drug-eluting stent", 1150),
        ("SC-MESH", "hernia mesh", 640),
    ],
    "pharmacy": [
        ("RX-ALBUMIN", "albumin 25% vial", 96),
        ("RX-IVIG", "immune globulin 10 g", 880),
        ("RX-SUGAM", "sugammadex 200 mg", 104),
        ("RX-APIX", "apixaban 5 mg bottle", 530),
    ],
}
PARTY = {
    "managed_care": "Northfield Health Plan",
    "supply_chain": "Meridian Surgical Supply",
    "pharmacy": "Lakeside Pharmaceutical Distribution",
}
EXCEPTION = {
    "managed_care": ("transfer", "the patient was transferred to another acute hospital"),
    "supply_chain": ("rush", "the order was shipped as an emergency rush order"),
    "pharmacy": ("shortage", "the product was sourced during a declared shortage"),
}


@dataclass
class Terms:
    code: str
    name: str
    area: str
    base: float
    amend: tuple[float, str] | None = None  # (rate, effective ISO date)
    exception: float | None = None
    tier: tuple[int, float] | None = None  # (min quantity, rate)


@dataclass
class Clause:
    id: str
    code: str
    kind: str  # base | amend | exception | tier
    text: str
    hard: bool = False


@dataclass
class Line:
    id: str
    area: str
    code: str
    date: str
    qty: int
    amount: float  # paid (managed care) or billed (supply, pharmacy)
    flag: str = ""


@dataclass
class World:
    terms: dict[str, Terms] = field(default_factory=dict)
    clauses: list[Clause] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)


def money(v: float) -> str:
    return f"${v:,.2f}"


def true_rate(t: Terms, line: Line) -> float:
    if line.flag and t.exception is not None:
        return t.exception
    if t.tier and line.qty >= t.tier[0]:
        return t.tier[1]
    if t.amend and line.date >= t.amend[1]:
        return t.amend[0]
    return t.base


def true_variance(t: Terms, line: Line) -> float:
    expected = true_rate(t, line) * line.qty
    gap = expected - line.amount if t.area == "managed_care" else line.amount - expected
    return round(gap, 2) if gap > 0.5 else 0.0


def _render(t: Terms, rng: random.Random, hard_share: float) -> list[Clause]:
    unit = "case" if t.area == "managed_care" else "unit"
    out = [
        Clause(
            f"{t.code}.1",
            t.code,
            "base",
            f"{PARTY[t.area]} agreement: the contracted rate for {t.name} ({t.code}) is {money(t.base)} per {unit}.",
        )
    ]
    if t.amend:
        rate, eff = t.amend
        y, m, d = eff.split("-")
        if rng.random() < hard_share:
            text = (
                f"Notwithstanding the schedule above, from the first day of {MONTHS[int(m) - 1]} {y} onward the parties "
                f"agree that {t.name} shall instead be reimbursed at {money(rate)}."
            )
            out.append(Clause(f"{t.code}.2", t.code, "amend", text, True))
        else:
            out.append(
                Clause(
                    f"{t.code}.2",
                    t.code,
                    "amend",
                    f"Amendment: effective {eff}, the rate for {t.code} is revised to {money(rate)} per {unit}.",
                )
            )
    if t.exception is not None:
        when = EXCEPTION[t.area][1]
        if rng.random() < hard_share:
            text = f"Where {when}, {money(t.exception)} applies to {t.name} in lieu of any other amount."
            out.append(Clause(f"{t.code}.3", t.code, "exception", text, True))
        else:
            out.append(
                Clause(
                    f"{t.code}.3",
                    t.code,
                    "exception",
                    f"Exception: if {when}, the rate for {t.code} is {money(t.exception)} per {unit}.",
                )
            )
    if t.tier:
        q, rate = t.tier
        if rng.random() < hard_share:
            text = f"Purchases of {t.name} reaching {q} or more on one order earn a price of {money(rate)} each."
            out.append(Clause(f"{t.code}.4", t.code, "tier", text, True))
        else:
            out.append(
                Clause(
                    f"{t.code}.4",
                    t.code,
                    "tier",
                    f"Volume tier: orders of at least {q} units of {t.code} are priced at {money(rate)} per unit.",
                )
            )
    return out


def generate(seed: int = 7, per_code: int = 8, hard_share: float = 0.3) -> World:
    rng = random.Random(seed)
    w = World()
    for area, items in CATALOG.items():
        for i, (code, name, base) in enumerate(items):
            t = Terms(code, name, area, float(base))
            up = 1.0 if area == "managed_care" else -1.0
            if i % 4 != 3:
                t.amend = (round(base * (1 + up * rng.choice([0.04, 0.06, 0.09]))), f"2026-{rng.choice([3, 4, 5]):02d}-01")
            if i % 2 == 0:
                factor = 0.55 if area == "managed_care" else 1.3
                t.exception = float(round(base * factor))
            if area != "managed_care" and i % 2 == 1:
                t.tier = (rng.choice([20, 40]), float(round(base * 0.85)))
            w.terms[code] = t
            w.clauses += _render(t, rng, hard_share)
            for n in range(per_code):
                month = rng.randint(1, 9)
                qty = rng.randint(1, 3) if area == "managed_care" else rng.choice([5, 10, 25, 50])
                line = Line(f"L-{code}-{n:02d}", area, code, f"2026-{month:02d}-{rng.randint(1, 27):02d}", qty, 0.0)
                if t.exception is not None and rng.random() < 0.25:
                    line.flag = EXCEPTION[area][0]
                rate = true_rate(t, line)
                if rng.random() < 0.3:  # planted loss: the other party applied a stale or wrong price
                    rate *= 0.9 if area == "managed_care" else 1.12
                line.amount = round(rate * qty, 2)
                w.lines.append(line)
    return w
