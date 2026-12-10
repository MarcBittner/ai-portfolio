"""Visit-prep facts computed from a chart. The schedule is deliberately simplified and is not for clinical use."""
from __future__ import annotations

# (vaccine, [(recommended age in months, overdue after months)], minimum weeks between doses)
SCHEDULE = [
    ("HepB", [(0, 1), (1, 3), (6, 19)], 4),
    ("DTaP", [(2, 3), (4, 5), (6, 7), (15, 19), (48, 84)], 4),
    ("IPV", [(2, 3), (4, 5), (6, 19), (48, 84)], 4),
    ("Hib", [(2, 3), (4, 5), (6, 7), (12, 16)], 4),
    ("PCV", [(2, 3), (4, 5), (6, 7), (12, 16)], 4),
    ("MMR", [(12, 16), (48, 84)], 4),
    ("Varicella", [(12, 16), (48, 84)], 12),
]
# (screening, ages in months at which it is due); a visit within 5 months after that age counts
SCREENINGS = [
    ("developmental screening", (9, 18, 30)),
    ("autism screening", (18, 24)),
    ("lead test", (12, 24)),
    ("vision check", (36, 48, 60)),
]
PERCENTILE_LINES = (5, 10, 25, 50, 75, 90, 95)
WEEKS_PER_MONTH = 4.35


def vaccines(age: int, given: dict[str, list[int]]) -> list[dict]:
    """`given` maps vaccine to the ages (months) at which each dose was recorded."""
    out = []
    for name, doses, min_weeks in SCHEDULE:
        had = sorted(given.get(name, []))
        if len(had) >= len(doses):
            continue
        due_at, late_after = doses[len(had)]
        if age < due_at:
            continue
        if had and (age - had[-1]) * WEEKS_PER_MONTH < min_weeks:
            status, why = "wait", f"last dose at {had[-1]} months; needs {min_weeks} weeks between doses"
        elif age > late_after:
            status, why = "overdue", f"recommended at {due_at} months"
        else:
            status, why = "due", f"recommended at {due_at} months"
        out.append({"vaccine": name, "dose": len(had) + 1, "status": status, "why": why})
    return out


def screenings(age: int, done: list[list]) -> list[str]:
    """`done` is a list of [screening, age in months]."""
    due = []
    for name, ages in SCREENINGS:
        for at in ages:
            if at <= age <= at + 5 and not any(n == name and a >= at for n, a in done):
                due.append(name)
    return due


def growth_flag(weights: list[list[int]]) -> str | None:
    """`weights` is [[age in months, weight percentile]] oldest first. Flags a fall across two major lines."""
    if len(weights) < 2:
        return None
    now = weights[-1][1]
    peak = max(p for _, p in weights[:-1])
    crossed = sum(now < line <= peak for line in PERCENTILE_LINES)
    if crossed >= 2:
        return f"weight fell from percentile {peak} to {now}, across {crossed} major lines"
    return None


def prepare(chart: dict) -> dict:
    vax = vaccines(chart["age"], chart["given"])
    return {
        "vaccines": vax,
        "screenings": screenings(chart["age"], chart["screened"]),
        "growth": growth_flag(chart["weights"]),
        "concerns": chart["concern"],
    }
