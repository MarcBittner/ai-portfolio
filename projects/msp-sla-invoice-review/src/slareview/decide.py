"""Turns the two audits into what to pay, what to hold back and what to do about the contract."""
from datetime import date, timedelta
from fractions import Fraction
from math import ceil, floor

from .contract import Contract, Review
from .invoice import money


def exact(n: float) -> Fraction:
    return Fraction(str(n))


def share(m: dict) -> Fraction | None:
    return Fraction(100 * m["met"], m["counted"]) if m["counted"] else None


def shown(rate: Fraction | None) -> float | None:
    """Rounded down, so 89.97 never reads as the 90 it failed to reach."""
    return None if rate is None else floor(rate * 10) / 10


def wins(measures: dict[str, dict], line: Fraction) -> int:
    """Missed results that would have to become met for every measure to reach the line."""
    return sum(max(0, ceil(line * m["counted"] / 100) - m["met"]) for m in measures.values())


def back(first: date, months: int) -> str:
    n = first.year * 12 + first.month - 1 - months
    return f"{n // 12}-{n % 12 + 1:02d}"


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def decide(contract: Contract, review: Review, measures: dict[str, dict], invoice: dict) -> dict:
    rates = {k: share(m) for k, m in measures.items()}
    known = {k: r for k, r in rates.items() if r is not None}
    worst = min(known, key=known.get) if known else None
    rate = known[worst] if worst else None
    tier = next((t for t in reversed(contract.credit_tiers) if rate is not None and rate < exact(t.below)), None)
    percent = tier.credit if tier else 0.0
    credit = _cut(invoice["recurring"], percent)

    to_next = None
    if tier:
        line = exact(tier.below)
        above = [t.credit for t in contract.credit_tiers if t.below > tier.below]
        to_next = {"tickets": wins(measures, line), "credit_percent": above[-1] if above else 0}

    dispute_by = review.invoice_date + timedelta(days=contract.dispute_days)
    open_window = review.today <= dispute_by
    held = money(invoice["overbilled"]) + credit
    pay = money(invoice["invoiced"]) - (held if open_window else 0)

    months = [back(review.first, i) for i in range(contract.window_months)]
    past = {h.month: exact(h.rate) for h in contract.history if h.month != review.period}
    misses = [m for m in months if m in past and past[m] < exact(contract.sla_target)]
    missed_now = rate is not None and rate < exact(contract.sla_target)
    misses = sorted([*misses, *([review.period] if missed_now else [])])
    right = len(misses) >= contract.misses_for_exit
    notice_by = contract.renewal_date - timedelta(days=contract.notice_days)
    in_time = review.today <= notice_by
    left = max(0, (contract.renewal_date - review.today).days)
    fee = _cut(invoice["recurring"] * 12 / 365 * left, contract.exit_fee_percent)
    term = money(invoice["recurring"] * contract.renewal_months)

    n, limit = len(misses), contract.misses_for_exit
    count = f"{n} {'month' if n == 1 else 'months'} under {contract.sla_target:g}% in the last {contract.window_months}"
    window = (f"Notice is due by {day(notice_by)}; after that the contract renews on {day(contract.renewal_date)} "
              f"for {contract.renewal_months} months, about ${term:,.0f}.")
    if right and in_time:
        action, headline = "notice", f"Send notice by {day(notice_by)}, then negotiate"
        why = f"{count}, and {limit} give the right to leave without the exit fee. {window}"
    elif right:
        action, headline = "exit", "Use the right to leave without the exit fee"
        why = (f"{count}, which gives that right. The notice date, {day(notice_by)}, has passed, so this is the only way "
               f"out before the renewal that does not cost the exit fee.")
    elif missed_now:
        action, headline = "improve", "Ask for a written improvement plan"
        why = f"{count}; {limit} would give the right to leave without the exit fee. " + (
            window if in_time else f"The notice date, {day(notice_by)}, has passed.")
    else:
        action, headline = "watch", "No step against the provider this month"
        why = (f"This month {'has no counted tickets' if rate is None else 'reached the service level'}. {count}. "
               + (window if in_time else f"The notice date, {day(notice_by)}, has passed."))

    return {
        "measure": worst, "rate": shown(rate), "rates": {k: shown(r) for k, r in rates.items()},
        "credit_percent": percent, "credit": float(credit), "to_next_tier": to_next,
        "to_target": wins(measures, exact(contract.sla_target)),
        "pay_now": float(pay), "claim_later": 0.0 if open_window else float(held), "held": float(held),
        "dispute_by": dispute_by.isoformat(), "dispute_by_text": day(dispute_by),
        "dispute_days_left": (dispute_by - review.today).days,
        "misses": misses, "misses_needed": limit, "exit_right": right, "exit_fee": float(fee),
        "notice_by": notice_by.isoformat(), "notice_by_text": day(notice_by),
        "notice_days_left": (notice_by - review.today).days,
        "action": action, "headline": headline, "why": why,
    }


def _cut(amount: float, percent: float):
    return money(float(exact(amount) * exact(percent) / 100))
