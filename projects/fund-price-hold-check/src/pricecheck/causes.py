"""The seven causes. Each is one function: does it fit this line, and which correction would the books need.

The effect on the price is never stated by hand: it is read off the correction's own entry.
"""

from dataclasses import dataclass
from decimal import Decimal

from .book import ZERO, Line, Month, delivery_day

# Accounts whose balance is part of what the fund is worth. "set_aside" is a debt: a debit lowers the debt.
WORTH = ("cash", "investments", "set_aside")


@dataclass(frozen=True)
class Posting:
    account: str
    debit: Decimal
    credit: Decimal


@dataclass(frozen=True)
class Part:
    cause: str
    lines: tuple[Line, ...]
    entry: tuple[Posting, ...] = ()
    bank_wrong: bool = False


def post(debit_account: str, credit_account: str, amount: Decimal) -> tuple[Posting, ...]:
    """A balanced pair; a negative amount swaps the two sides."""
    if not amount:
        return ()
    if amount < 0:
        debit_account, credit_account, amount = credit_account, debit_account, -amount
    return (Posting(debit_account, amount, ZERO), Posting(credit_account, ZERO, amount))


def worth_change(entry: tuple[Posting, ...]) -> Decimal:
    return sum((p.debit - p.credit for p in entry if p.account in WORTH), ZERO)


def trade_not_settled(month: Month, line: Line) -> Part | None:
    if line.side == "books" and line.kind == "trade" and delivery_day(line.date) > month.month_end:
        return Part("trade_not_settled", (line,))
    return None


def dividend_not_paid(month: Month, line: Line) -> Part | None:
    if line.side == "books" and line.kind == "dividend" and line.due and line.due > month.month_end:
        return Part("dividend_not_paid", (line,))
    return None


def set_aside_payment(month: Month, line: Line) -> list[Part]:
    if line.side != "bank" or line.kind != "money" or line.security or line.amount >= 0:
        return []
    return [Part("set_aside_payment", (line, owed), post("set_aside", "cash", -line.amount))
            for owed in month.books if owed.kind == "set_aside" and owed.amount == -line.amount]


def cost_not_set_aside(month: Month, line: Line) -> Part | None:
    if line.side == "bank" and line.kind == "money" and not line.security and line.amount < 0:
        return Part("cost_not_set_aside", (line,), post("expense", "cash", -line.amount))
    return None


def cost_kept_back(bank: Line, books: Line) -> Part:
    """The same cause seen on a dividend: the bank paid less than the books expect, the rest was kept back."""
    return Part("cost_not_set_aside", (bank, books), post("expense", "cash", books.amount - bank.amount))


def booked_twice(month: Month, line: Line) -> Part:
    """The caller has found the twin. Taking the second entry back must undo exactly what it did."""
    if line.side == "bank":
        return Part("booked_twice", (line,), bank_wrong=True)
    if line.kind == "money":
        entry = post("cash", "expense" if line.amount < 0 else "income", -line.amount)
    elif line.kind == "dividend":
        entry = post("income", "cash", line.amount)
    elif line.kind == "trade":
        # The money comes back at the trade price; the shares leave at today's price. The rest is gain or loss.
        paid, now = -line.amount, line.shares * _price(month, line.security)
        entry = post("cash", "investments", paid) + post("gain_loss", "investments", now - paid)
    else:
        entry = post("gain_loss", "investments", line.shares * _price(month, line.security))
    return Part("booked_twice", (line,), entry)


def split_one_side(month: Month, line: Line) -> Part | None:
    if line.kind != "split":
        return None
    if line.side == "books":
        return Part("split_one_side", (line,), bank_wrong=True)
    return Part("split_one_side", (line,), post("investments", "gain_loss", line.shares * _price(month, line.security)))


def old_price(month: Month, bank: Line, books: Line) -> Part | None:
    bank_old, books_old = bank.due < month.month_end, books.due < month.month_end
    if bank_old == books_old:
        return None
    if bank_old:
        return Part("old_price", (bank, books), bank_wrong=True)
    return Part("old_price", (bank, books), post("investments", "gain_loss", books.shares * (bank.price - books.price)))


def _price(month: Month, security: str) -> Decimal:
    """The month-end price: the books' unless theirs is the older one, so that shares added or taken back are
    not valued at a price that another correction replaces."""
    held = [x for x in (*month.books, *month.bank) if x.kind == "holding" and x.security == security]
    current = [x for x in held if x.due == month.month_end] or held
    if current:
        return current[0].price
    trades = [x.price for x in month.books if x.kind == "trade" and x.security == security]
    return trades[-1] if trades else ZERO


NAMES = {
    "trade_not_settled": "Trade not delivered yet",
    "dividend_not_paid": "Dividend earned, not paid yet",
    "set_aside_payment": "Payment of a cost already set aside",
    "cost_not_set_aside": "Cost nobody had set aside",
    "booked_twice": "Same entry booked twice",
    "split_one_side": "Share split entered on one side only",
    "old_price": "Old price on one side",
}
ORDER = tuple(NAMES)
