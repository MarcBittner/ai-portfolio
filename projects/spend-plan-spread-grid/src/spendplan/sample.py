"""An invented agency's spend plan for one fiscal year, the same on every start."""

import random
from dataclasses import dataclass
from functools import lru_cache

CLOSED = 3
MONTHS = 12

PROGRAMS = {
    "Field Operations": [
        ("Regional Response", 7_000_000),
        ("Site Safety", 4_700_000),
        ("Equipment Readiness", 3_900_000),
        ("Field Training", 2_800_000),
    ],
    "Grants Administration": [
        ("Formula Grants", 11_200_000),
        ("Competitive Grants", 6_400_000),
        ("Grant Oversight", 2_100_000),
    ],
    "Inspections": [
        ("Scheduled Inspections", 5_300_000),
        ("Complaint Response", 2_600_000),
        ("Inspector Certification", 1_400_000),
    ],
    "Laboratory Services": [
        ("Sample Testing", 4_100_000),
        ("Reference Methods", 1_900_000),
        ("Laboratory Modernization", 3_300_000),
    ],
    "Information Technology": [
        ("Enterprise Systems", 6_800_000),
        ("Service Desk", 2_400_000),
        ("Security Operations", 3_700_000),
    ],
    "Administration": [
        ("Human Capital", 2_200_000),
        ("Financial Management", 2_900_000),
        ("Facilities", 3_600_000),
    ],
}

PAYROLL, BENEFITS = "11.1 Full-time permanent pay", "12.1 Personnel benefits"
TRAVEL, RENT = "21.0 Travel", "23.2 Rent to others"
SERVICES, SUPPLIES, EQUIPMENT = "25.2 Contract services", "26.0 Supplies", "31.0 Equipment"
SHARES = {PAYROLL: 0.34, BENEFITS: 0.12, TRAVEL: 0.08, RENT: 0.07, SERVICES: 0.27, SUPPLIES: 0.05, EQUIPMENT: 0.07}

SHORT_OFFICE, CUT = "Field Operations", 1_200_000
SHIFT = {"line": ("Field Operations", "Regional Response", SERVICES), "from": 8, "to": 5, "amount": 380_000}


@dataclass(frozen=True)
class Sample:
    lines: tuple[tuple[str, str, str], ...]
    values: tuple[int, ...]
    obligated: tuple[int, ...]
    committed: tuple[int, ...]
    allotments: dict[str, list[int]]


def _month_weights(kind: str, rng: random.Random) -> list[float]:
    if kind in (PAYROLL, BENEFITS, RENT):
        return [1.0] * MONTHS
    if kind == TRAVEL:
        return [0.7, 0.8, 0.4, 0.7, 0.9, 1.2, 1.3, 1.4, 1.3, 1.0, 0.9, 0.8]
    if kind == EQUIPMENT:
        weights = [0.15] * MONTHS
        for month in rng.sample(range(2, MONTHS), 3):
            weights[month] = 2.5
        return weights
    return [rng.uniform(0.6, 1.5) for _ in range(MONTHS)]


def _held(kind: str, month: int, amount: int, rng: random.Random) -> tuple[int, int]:
    """Obligated and committed money in one month."""
    if month < CLOSED or kind == RENT:
        return amount, 0
    if kind in (PAYROLL, BENEFITS):  # staff on board are projected to be paid
        return 0, round(amount * 0.94)
    if kind in (SERVICES, EQUIPMENT):
        draw = rng.random()
        if draw < 0.4:
            return amount, 0
        return (0, amount) if draw < 0.55 else (0, 0)
    if month < CLOSED + 2:
        return 0, round(amount * rng.uniform(0.4, 0.8))
    return 0, 0


@lru_cache(maxsize=1)
def load() -> Sample:
    rng = random.Random(2027)
    lines, values, obligated, committed = [], [], [], []
    for office, programs in PROGRAMS.items():
        for program, total in programs:
            for kind, share in SHARES.items():
                weights = _month_weights(kind, rng)
                row = [round(total * share * w / sum(weights) / 100) * 100 for w in weights]
                if (office, program, kind) == SHIFT["line"]:
                    # The contract a second analyst brings forward: planned for June, not yet committed.
                    row[SHIFT["from"]] = 420_000
                held = [_held(kind, m, v, rng) for m, v in enumerate(row)]
                if (office, program, kind) == SHIFT["line"]:
                    held[SHIFT["from"]] = held[SHIFT["to"]] = (0, 0)
                lines.append((office, program, kind))
                values += row
                obligated += [o for o, _ in held]
                committed += [c for _, c in held]
    return Sample(tuple(lines), tuple(values), tuple(obligated), tuple(committed), _allotments(lines, values))


def _allotments(lines: list[tuple[str, str, str]], values: list[int]) -> dict[str, list[int]]:
    from .rules import cumulative

    out = {}
    for office, totals in cumulative([line[0] for line in lines], values).items():
        if office == SHORT_OFFICE:
            out[office] = [totals[0] + 40_000, totals[1] + 450_000, totals[2] - 1_000_000, totals[3] - CUT]
        else:
            out[office] = [t + room for t, room in zip(totals, (30_000, 120_000, 150_000, 90_000), strict=True)]
    return out
