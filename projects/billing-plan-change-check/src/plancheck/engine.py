"""Runs one policy through one billing plan, day by day where something happens. Money is in whole cents."""

from __future__ import annotations

import calendar
import heapq
from dataclasses import dataclass, field
from datetime import date, timedelta

from .book import Account
from .plan import Plan


@dataclass
class Installment:
    number: int
    due: date
    amount: int
    fee: int = 0
    sent: date | None = None
    billed: int = 0
    paid: int = 0
    paid_on: date | None = None
    notice: date | None = None
    cancels: date | None = None
    rolled: bool = False
    changed_after_sent: int = 0

    @property
    def open(self) -> int:
        return self.amount + self.fee - self.paid


@dataclass
class Outcome:
    installments: list[Installment]
    owed: int
    refunded: int = 0
    cancelled: date | None = None
    story: list[tuple[date, str]] = field(default_factory=list)


def usd(value: int) -> str:
    return f"{'-' if value < 0 else ''}${abs(value) / 100:,.2f}"


def split(total: int, parts: int, remainder: str) -> list[int]:
    """Equal parts in cents. What is left over goes on the first or the last one."""
    share = total // parts
    out = [share] * parts
    out[0 if remainder == "first" else -1] += total - share * parts
    return out


def month_later(anchor: date, months: int) -> date:
    y, m = divmod(anchor.month - 1 + months, 12)
    return date(anchor.year + y, m + 1, min(anchor.day, calendar.monthrange(anchor.year + y, m + 1)[1]))


def schedule(premium: int, effective: date, plan: Plan) -> list[Installment]:
    down = (premium * plan["downPayment/@percent"] + 50) // 100
    first = effective + timedelta(days=plan["installments/@firstDueAfterDays"])
    parts = split(premium - down, plan["installments/@count"], plan["installments/@remainder"])
    return [Installment(0, effective, down)] + [Installment(n, month_later(first, n - 1), a) for n, a in enumerate(parts, 1)]


def run(account: Account, plan: Plan) -> Outcome:
    """The whole term of one policy, from the down payment to the last invoice or the cancellation."""
    items = schedule(account.premium, account.effective, plan)
    out = Outcome(items, account.premium)
    lead = timedelta(days=plan["invoice/@leadDays"])
    days: list[date] = []

    def visit(day: date) -> None:
        heapq.heappush(days, day)

    def send(item: Installment, day: date) -> None:
        item.sent = day
        item.fee = plan["invoice/@installmentFee"] if item.number else 0
        item.billed = item.amount + item.fee
        visit(pays_on(item))
        visit(item.due + timedelta(days=plan["nonPay/@graceDays"]))

    def pays_on(item: Installment) -> date:
        if item.number == 0 or account.habit.after_invoice is None:
            return item.due
        return item.sent + timedelta(days=account.habit.after_invoice)

    for item in items:
        visit(max(account.effective, item.due - lead))
    for day, _ in account.endorsements:
        visit(day)

    done: date | None = None
    while days:
        day = heapq.heappop(days)
        if day == done:
            continue
        done = day

        for when, change in account.endorsements:
            if when == day:
                out.owed += change
                adjust(out, change, day, account.effective, plan, visit)

        for n, item in enumerate(items):
            if item.sent or item.rolled or item.amount <= 0 or max(account.effective, item.due - lead) > day:
                continue
            later = items[n + 1 :]
            if item.number and item.amount < plan["invoice/@minimum"] and later:
                later[0].amount += item.amount
                out.story.append(
                    (day, f"Invoice {item.number} would be only {usd(item.amount)}. It is added to number {later[0].number}.")
                )
                item.amount, item.rolled = 0, True
                continue
            send(item, day)

        for item in items:
            stopped = account.habit.stops_after is not None and item.number > account.habit.stops_after
            if item.sent and item.paid_on is None and pays_on(item) == day and not stopped:
                item.paid = item.billed - (account.habit.short if item.number else 0)
                item.paid_on = day

        for item in items:
            if not item.sent or item.open <= plan["nonPay/@tolerance"]:
                continue
            if item.notice is None and item.due + timedelta(days=plan["nonPay/@graceDays"]) <= day < account.expires:
                item.notice, item.cancels = day, day + timedelta(days=plan["nonPay/@noticeDays"])
                visit(item.cancels)
                out.story.append(
                    (day, f"{usd(item.open)} of invoice {item.number} is still open. A cancellation notice goes out.")
                )
            elif item.cancels == day < account.expires:
                out.cancelled = day
                out.story.append((day, f"{usd(item.open)} of invoice {item.number} was not paid. The policy is cancelled."))
        if out.cancelled:
            break
    return out


def adjust(out: Outcome, change: int, day: date, effective: date, plan: Plan, visit) -> None:
    """Puts a premium change on the installments. Only recalculate="all" may touch an invoice that was sent."""
    items = out.installments
    spread = plan["adjustment/@increase" if change > 0 else "adjustment/@decrease"] == "spread"
    everything = plan["adjustment/@recalculate"] == "all"
    lead = timedelta(days=plan["invoice/@leadDays"])

    def takes_it(i: Installment) -> bool:
        if not i.number or i.rolled:
            return False
        if i.sent:
            return spread and everything and i.due >= day
        # An invoice that a decrease brought to zero is never sent. Once its day has passed, it cannot take an increase.
        return max(effective, i.due - lead) >= day

    targets = [i for i in items if takes_it(i)]
    word = f"The premium {'rises' if change > 0 else 'falls'} by {usd(abs(change))}"

    if change > 0 and not targets:
        extra = Installment(items[-1].number + 1, day + lead, change)
        items.append(extra)
        visit(day)
        out.story.append((day, f"{word}. No invoice is left to send, so it gets an invoice of its own."))
        return

    before = {i.number: i.amount for i in targets}
    left = change
    if change > 0 and not spread:
        targets[0].amount += change
        left = 0
    elif change > 0:
        for item, part in zip(targets, split(change, len(targets), plan["installments/@remainder"]), strict=True):
            item.amount += part
        left = 0
    elif not spread:
        for item in targets:
            part = max(left, -item.amount)
            item.amount += part
            left -= part
    else:
        while left < 0 and (room := [i for i in targets if i.amount > 0]):
            # split() works on positive cents, so a decrease is split and then taken off
            for item, part in zip(room, split(-left, len(room), plan["installments/@remainder"]), strict=True):
                part = min(part, item.amount)
                item.amount -= part
                left += part
    out.refunded += -left

    touched = [i for i in targets if i.amount != before[i.number]]
    for item in touched:
        if item.sent:
            item.changed_after_sent += item.amount - before[item.number]
    where = (
        "nothing that is still to be sent"
        if not touched
        else f"invoice {touched[0].number}"
        if len(touched) == 1
        else f"invoices {touched[0].number} to {touched[-1].number}"
    )
    out.story.append((day, f"{word}. It changes {where}." + (f" {usd(-left)} is refunded." if left else "")))
    for item in touched:
        if item.sent:
            out.story.append(
                (
                    day,
                    f"Invoice {item.number} was sent on {item.sent:%b} {item.sent.day} for {usd(item.billed)}. Now it asks for {usd(item.amount + item.fee)}. The customer holds the old one.",
                )
            )
