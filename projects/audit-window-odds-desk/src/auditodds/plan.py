"""Weighs one audit window against another: odds, engineering days, gaps and contracts."""

from calendar import monthrange
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import combinations
from math import ceil, prod

from .odds import outcome, sample_size
from .records import CONTROLS, Contract, Item

RECENT = 84  # days that say how things run now
SHORTEST = 3  # months; auditors rarely accept less


@dataclass(frozen=True)
class Settings:
    today: date
    last_report_end: date  # the day the previous report stops
    start: date
    end: date
    budget: float  # engineering days
    largest_sample: int = 25
    longest_gap: int = 90  # days without cover that customers would still accept a letter for
    report_after: int = 42  # days from the end of the window to the finished report
    days: dict[str, float] = field(default_factory=dict)  # engineering days for each fix

    def cost(self, control: str) -> float:
        return self.days.get(control, next(c.days for c in CONTROLS if c.id == control))


def tally(items: list[Item], control: str, lead: int, s: Settings, start: date, end: date, fixed: bool):
    """Records and failures in the window: those on file, and those still to come at the present rate."""
    mine = [i for i in items if i.control == control]
    inside = [i for i in mine if start <= i.day <= end]
    works = s.today + timedelta(days=lead)
    past = [i for i in inside if not i.pending]
    failed = [i for i in past if not i.ok]
    # A pending record is saved only if the fix is in place by its due date.
    lost = [i for i in inside if i.pending and not (fixed and i.day >= works)]
    population, failures = len(inside), len(failed) + len(lost)
    coming = missed = 0
    if control != "VEN-1" and end > s.today:  # vendor reviews are already on file with their due dates
        first = max(start, s.today + timedelta(days=1))
        since = s.today - timedelta(days=RECENT)
        recent = [i for i in mine if since < i.day <= s.today]
        days = (end - first).days + 1
        coming = round(len(recent) / RECENT * days)
        broken = days
        if fixed:
            broken = max(0, min(days, (works - first).days))
        missed = min(coming, ceil(sum(not i.ok for i in recent) / RECENT * broken - 1e-9))
    return population + coming, failures + missed, failed, len(lost) + missed


@dataclass(frozen=True)
class Exposure:
    customer: str
    yearly: float
    at_risk: float
    why: str


def exposure(c: Contract, qualified: float, gap: int, report: date) -> Exposure:
    if c.no_gap and gap > 0:
        return Exposure(c.customer, c.yearly, c.yearly, f"Contract allows no gap, and {gap} days are not covered")
    if c.needs_by and c.needs_by < report:
        return Exposure(c.customer, c.yearly, c.yearly, f"Needs the report by {c.needs_by:%-d %b %Y}, it comes later")
    if c.clean_opinion:
        return Exposure(
            c.customer, c.yearly, c.yearly * qualified, "Asks for a clean opinion: counted at the chance of losing it"
        )
    return Exposure(c.customer, c.yearly, 0.0, "Any finished report will do")


def evaluate(items: list[Item], deals: list[Contract], s: Settings, start: date, end: date, fixes: frozenset[str]):
    rows = []
    for c in CONTROLS:
        population, failures, failed, coming = tally(items, c.id, c.lead, s, start, end, c.id in fixes)
        n = sample_size(population, s.largest_sample)
        rows.append((c, population, failures, failed, coming, n, outcome(population, failures, n)))
    return rows, summary(rows, deals, s, start, end, fixes)


def gap_days(start: date, s: Settings) -> int:
    return max(0, (start - s.last_report_end).days - 1)


def summary(rows, deals, s: Settings, start: date, end: date, fixes: frozenset[str]) -> dict:
    qualified = 1 - prod(1 - r[6].fails for r in rows if r[0].qualifies)
    clean = prod(r[6].clean for r in rows)
    gap = gap_days(start, s)
    report = end + timedelta(days=s.report_after)
    risks = [exposure(d, qualified, gap, report) for d in deals]
    return {
        "start": start,
        "end": end,
        "fixes": sorted(fixes),
        "days": sum(s.cost(f) for f in fixes),
        "qualified": max(0.0, qualified),
        "clean": clean,
        "gap": gap,
        "report": report,
        "at_risk": sum(r.at_risk for r in risks),
        "contracts": risks,
    }


def left_out(items: list[Item], start: date, s: Settings) -> int:
    """Failures on record after the last report and before this window: no auditor would test them."""
    return sum(s.last_report_end < i.day < start and not i.ok and not i.pending for i in items)


def month_starts(first: date, last: date) -> list[date]:
    out, y, m = [first], first.year, first.month
    while True:
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        if date(y, m, 1) > last:
            return out
        out.append(date(y, m, 1))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def windows(s: Settings) -> tuple[list[date], list[date]]:
    """Starts from the planned one on, by month; ends at the month ends around the planned one."""
    ends = {s.end}
    base = s.end.replace(day=1)
    for n in (-1, 1, 2):
        m = add_months(base, n)
        last = m.replace(day=monthrange(m.year, m.month)[1])
        if last > s.today:
            ends.add(last)
    return month_starts(s.start, s.end), sorted(ends)


def long_enough(start: date, end: date) -> bool:
    return add_months(start, SHORTEST) <= end + timedelta(days=1)


def rank(plan: dict, s: Settings):
    moved = (plan["start"] != s.start) + (plan["end"] != s.end)
    return (
        round(plan["at_risk"]),
        round(plan["qualified"], 4),
        moved,
        -round(plan["clean"], 4),
        plan["days"],
        plan["report"],
        plan["fixes"],
    )


def ask(deals: list[Contract], plans: list[dict], best: dict, s: Settings) -> dict | None:
    """The one customer whose yes to a gap would save the most contract money, if any would."""
    options = []
    for i, deal in enumerate(deals):
        if not deal.no_gap:
            continue
        softer = replace(deal, no_gap=False)

        def total(p, i=i, softer=softer):
            new = exposure(softer, p["qualified"], p["gap"], p["report"]).at_risk
            return p["at_risk"] - p["contracts"][i].at_risk + new

        plan = min(plans, key=lambda p: (round(total(p)), rank(p, s)))
        saved = best["at_risk"] - total(plan)
        if saved >= 1:
            options.append(
                {
                    "customer": deal.customer,
                    "saves": saved,
                    "at_risk": total(plan),
                    "start": plan["start"],
                    "end": plan["end"],
                    "gap": plan["gap"],
                    "fixes": plan["fixes"],
                }
            )
    return max(options, key=lambda o: o["saves"], default=None)


def search(items: list[Item], deals: list[Contract], s: Settings) -> dict:
    """Tries each window with each set of fixes the budget allows. Least contract money at risk wins."""
    starts, ends = windows(s)
    of = {c.id: [i for i in items if i.control == c.id] for c in CONTROLS}
    useful = [c.id for c in CONTROLS if tally(of[c.id], c.id, c.lead, s, s.start, max(ends), False)[3]]
    sets = [
        frozenset(x)
        for n in range(len(useful) + 1)
        for x in combinations(useful, n)
        if sum(s.cost(f) for f in x) <= s.budget
    ]
    plans, tried = [], 0
    for end in ends:
        for start in starts:
            if not long_enough(start, end) or gap_days(start, s) > max(s.longest_gap, gap_days(s.start, s)):
                continue
            made = {}
            for c in CONTROLS:
                for fixed in (False, True) if c.id in useful else (False,):
                    p, k, failed, coming = tally(of[c.id], c.id, c.lead, s, start, end, fixed)
                    n = sample_size(p, s.largest_sample)
                    made[c.id, fixed] = (c, p, k, failed, coming, n, outcome(p, k, n))
            for fixes in sets:
                tried += 1
                rows = [made[c.id, c.id in fixes] for c in CONTROLS]
                plans.append(summary(rows, deals, s, start, end, fixes))
    if not plans:
        return {"tried": 0, "ask": None, "best": None, "same_window": None, "lowest_odds": None}
    best = min(plans, key=lambda p: rank(p, s))

    def least(keep):
        some = [p for p in plans if keep(p)]
        return min(some, key=lambda p: rank(p, s)) if some else None

    return {
        "tried": tried,
        "ask": ask(deals, plans, best, s),
        "best": best,
        "same_window": least(lambda p: p["start"] == s.start and p["end"] == s.end),
        "lowest_odds": min(plans, key=lambda p: (round(p["qualified"], 4), *rank(p, s))),
    }
