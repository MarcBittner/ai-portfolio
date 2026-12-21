from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal


def half_up(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def period_bounds(period: str) -> tuple[date, date]:
    year, month = (int(p) for p in period.split("-"))
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


@dataclass(frozen=True)
class Segment:
    plan_code: str
    plan_name: str
    rate_mills: int
    base_fee_cents: int
    start: date


@dataclass
class Line:
    kind: str
    description: str
    amount_cents: int
    plan_code: str


@dataclass
class Bill:
    lines: list[Line]
    estimated_days: list[date]

    @property
    def total_cents(self) -> int:
        return sum(line.amount_cents for line in self.lines)


def estimate_reads(reads: dict[date, int], start: date, end: date) -> tuple[dict[date, int], list[date]]:
    known = [reads[d] for d in sorted(reads) if start <= d <= end]
    if not known:
        raise ValueError("no meter reads in the period")
    fill = sum(known) // len(known)
    filled, missing = {}, []
    day = start
    while day <= end:
        if day in reads:
            filled[day] = reads[day]
        else:
            filled[day] = fill
            missing.append(day)
        day += timedelta(days=1)
    return filled, missing


def compute_bill(segments: list[Segment], reads: dict[date, int], start: date, end: date) -> Bill:
    """Plan in force on a day is the latest segment starting on or before it. Energy is rounded per segment, base fee prorated by days on plan, both half-up."""
    segs = sorted(segments, key=lambda s: s.start)
    if not segs or segs[0].start > start:
        raise ValueError("no plan in force at the start of the period")
    filled, estimated = estimate_reads(reads, start, end)
    total_days = (end - start).days + 1
    lines: list[Line] = []
    for i, seg in enumerate(segs):
        if seg.start > end:
            break
        seg_start = max(seg.start, start)
        next_start = segs[i + 1].start if i + 1 < len(segs) else end + timedelta(days=1)
        seg_end = min(next_start - timedelta(days=1), end)
        if seg_end < seg_start:
            continue
        days = (seg_end - seg_start).days + 1
        wh = sum(filled[seg_start + timedelta(days=n)] for n in range(days))
        energy = half_up(Decimal(wh) * seg.rate_mills / 10000)
        label = f"{seg_start:%b %-d}-{seg_end:%b %-d}"
        lines.append(Line("energy", f"{label} {wh / 1000:.1f} kWh at {seg.rate_mills / 10:.1f}c on {seg.plan_name}", energy, seg.plan_code))
        if seg.base_fee_cents:
            fee = half_up(Decimal(seg.base_fee_cents) * days / total_days)
            lines.append(Line("base_fee", f"{label} base fee, {days} of {total_days} days", fee, seg.plan_code))
    return Bill(lines, estimated)
