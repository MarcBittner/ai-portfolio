"""Proportion of days covered (PDC), day by day.

A year is an integer with one bit per day, so "covered" is a bit and a count is a popcount.
"""
from dataclasses import dataclass, replace
from datetime import date, timedelta

from .load import Course, Fill

GOAL = 80  # percent of days covered that counts as a pass
MIN_PERIOD = 91
ALL_RULES = ("overlap", "hospital", "reversal")


@dataclass(frozen=True)
class Rules:
    overlap: bool = True   # early refills of one drug are used up one after the other
    hospital: bool = True  # hospital days leave the count, and the pills at home wait
    reversal: bool = True  # a reversed claim is not a fill

    def without(self, names) -> "Rules":
        return replace(self, **dict.fromkeys(names, False))


@dataclass
class Count:
    first: date
    days: int            # length of the period, hospital days included
    counted: int         # bits: days that count
    covered: int         # bits: days with medicine, from fills so far
    hospital: int
    fills: list[Fill]
    shifted: list[tuple[Fill, int, int]]  # fill, first and last day it really covers

    def bit(self, d: date) -> int:
        return (d - self.first).days

    def date(self, i: int) -> date:
        return self.first + timedelta(days=i)


def span(a: int, b: int) -> int:
    """Bits a to b, both included."""
    return ((1 << (b - a + 1)) - 1) << a if b >= a else 0


def count(c: Course, rules: Rules = Rules()) -> Count | None:
    fills = [f for f in c.fills if not (rules.reversal and f.reversed) and f.day <= c.end]
    if not fills:
        return None
    first = min(f.day for f in fills)
    n = (c.end - first).days + 1
    hospital = 0
    if rules.hospital:
        for a, b in c.stays:
            # The day of discharge is a day at home.
            hospital |= span(max((a - first).days, 0), min((b - first).days - 1, n - 1))
    covered, free, shifted = 0, {}, []
    for f in sorted(fills, key=lambda f: (f.day, f.rx)):
        d = (f.day - first).days
        if rules.overlap:
            d = max(d, free.get(f.drug, 0))
        left, start, last = f.supply, None, d
        while left and d < n:
            if not hospital >> d & 1:
                covered |= 1 << d
                left -= 1
                start = d if start is None else start
                last = d
            d += 1
        free[f.drug] = d + (left if d >= n else 0)
        if start is not None:
            shifted.append((f, start, last))
    return Count(first, n, span(0, n - 1) & ~hospital, covered & ~hospital, hospital, fills, shifted)


def percent(part: int, whole: int) -> float:
    return 100 * part / whole if whole else 0.0


def to_date(k: Count, today: date) -> float:
    past = span(0, min(k.bit(today), k.days - 1))
    return percent((k.covered & past).bit_count(), (k.counted & past).bit_count())


@dataclass
class Outlook:
    status: str  # secured, open, lost, out
    why: str
    pdc: float = 0
    need: int = 0            # covered days needed over the whole period
    total: int = 0
    missed: int = 0          # days already missed before today
    allowed: int = 0         # days that may be missed over the whole period
    runs_out: date | None = None    # first day without medicine from today on
    last_refill: date | None = None
    one_fill_90: date | None = None
    best: float = 0          # result if refilled today and never missed again
    worst: float = 0         # result if there is no further fill


def final(k: Count, refill: int | None, supply: int | None = None) -> int:
    """Covered days at the end of the period if medicine is in hand again from day `refill`."""
    got = k.covered
    if refill is not None:
        rest = k.counted & ~got & ~span(0, refill - 1)
        if supply is None:
            got |= rest
        else:
            d = refill
            while supply and d < k.days:
                if rest >> d & 1:
                    got |= 1 << d
                    supply -= 1
                d += 1
    return got.bit_count()


def outlook(c: Course, today: date, rules: Rules = Rules()) -> Outlook:
    k = count(c, rules)
    if k is None:
        return Outlook("out", "Every fill was reversed." if all(f.reversed for f in c.fills)
                       else "No fill before the member left the plan.")
    if today < k.first:
        return Outlook("out", "The first fill is after today's date.")
    total = k.counted.bit_count()
    need = -(-GOAL * total // 100)
    now = min(k.bit(today), k.days)
    past = span(0, now - 1)
    missed = (k.counted & past & ~k.covered).bit_count()
    out = Outlook("open", "", to_date(k, today), need, total, missed, total - need)
    out.worst = percent(final(k, None), total)
    if c.excluded:
        return replace(out, status="out", why=f"Also filled {c.excluded}, which takes the member out of this measure.")
    if len({f.day for f in k.fills}) < 2:
        return replace(out, status="out", why="Only one fill this year. The measure starts with the second.")
    if k.days < MIN_PERIOD:
        return replace(out, status="out", why=f"Only {k.days} days between the first fill and the end. The measure needs {MIN_PERIOD}.")
    if final(k, None) >= need:
        return replace(out, status="secured", why="Passes even without another fill.", best=percent(final(k, now), total))
    if now >= k.days or final(k, now) < need:
        return replace(out, status="lost", best=percent(final(k, now), total),
                       why=f"Missed {missed} days. Only {total - need} were allowed.")
    out.best = percent(final(k, now), total)
    i = now
    while i + 1 < k.days and final(k, i + 1) >= need:
        i += 1
    # Hospital days ahead are not known; the last safe day is a day the member can be at the counter.
    out.last_refill = k.date(i)
    gap = k.counted & ~k.covered & ~past
    out.runs_out = k.date((gap & -gap).bit_length() - 1)
    for j in range(i, now - 1, -1):
        if final(k, j, 90) >= need:
            out.one_fill_90 = k.date(j)
            break
    left = total - need - missed
    out.why = (f"May miss {left} more day{'' if left == 1 else 's'} this year." if left
               else "May not miss another day.")
    return out


def projection(c: Course, today: date, rules: Rules = Rules()) -> list[float]:
    """Year-end result for a refill on each day from today to the end."""
    k = count(c, rules)
    if k is None or today < k.first:
        return []
    total = k.counted.bit_count()
    return [round(percent(final(k, i), total), 2) for i in range(k.bit(today), k.days)]


def lacking(c: Course, f: Fill) -> Course:
    return replace(c, fills=[g for g in c.fills if g is not f])


def explain(c: Course, today: date, theirs: float) -> dict:
    """Find the smallest change of rules that turns our number into theirs."""
    ours = to_date(count(c), today) if count(c) else 0.0
    near = lambda v: abs(v - theirs) <= 0.5
    if near(ours):
        return {"cause": "same", "ours": ours}
    for size in (1, 2, 3):
        hits = []
        for i in range(8):
            off = [r for b, r in enumerate(ALL_RULES) if i >> b & 1]
            if len(off) == size and (k := count(c, Rules().without(off))) and near(to_date(k, today)):
                hits.append(off)
        if hits:
            return {"cause": "rules", "ours": ours, "off": hits[0], "also": hits[1:]}
    fits = [f for f in c.fills if not f.reversed and (k := count(lacking(c, f))) and near(to_date(k, today))]
    if fits:
        return {"cause": "fill", "ours": ours, "fill": fits[0], "also": fits[1:]}
    return {"cause": "unknown", "ours": ours}
