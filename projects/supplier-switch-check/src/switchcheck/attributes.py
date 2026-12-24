"""From one person's records to the attributes and the lender's answer."""
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from itertools import pairwise

from .definitions import Definition
from .matching import pair
from .values import NoNumber, Value, quotient

TRANSFER_DAYS = 3


@dataclass(frozen=True, slots=True)
class Record:
    ref: int
    account: str
    day: int
    cents: int
    out: bool
    text: str
    pending: bool = False
    use: str = ""


@dataclass(frozen=True, slots=True)
class Account:
    id: str
    kind: str
    name: str
    mask: str | None
    balance: int | None


@dataclass(frozen=True)
class Books:
    """Records with a use each, and the accounts they belong to."""

    records: tuple[Record, ...]
    accounts: Mapping[str, Account]


def read_side(side: dict) -> Books:
    accounts = {a["id"]: Account(a["id"], a["kind"], a["name"], a["mask"], a["balance_cents"]) for a in side["accounts"]}
    records = tuple(Record(r["ref"], r["account"], date.fromisoformat(r["date"]).toordinal(), r["cents"], r["direction"] == "out",
                           r["text"], r["status"] == "pending") for r in side["records"])
    return Books(records, accounts)


# Pay pattern

def pattern_of(days: Iterable[int]) -> tuple[str, str]:
    """The rhythm of a row of deposits, found from the gaps with room for weekends and holidays."""
    days = sorted(set(days))
    if len(days) < 3:
        return "none", "fewer than three deposits"
    gaps = [b - a for a, b in pairwise(days)]

    def fit(low, high):
        return sum(low <= g <= high for g in gaps) / len(gaps) >= 0.75

    weekday_share = Counter(d % 7 for d in days).most_common(1)[0][1] / len(days)
    middle = sorted(gaps)[len(gaps) // 2]
    why = f"the usual gap is {middle} days"
    if fit(5, 9):
        return "weekly", why
    if fit(11, 20):
        # Every two weeks stays on one weekday; twice a month stays on two days of the month and wanders over the week.
        return ("every two weeks" if weekday_share >= 0.7 else "twice a month"), why
    if fit(25, 36):
        return "monthly", why
    return "irregular", f"gaps from {min(gaps)} to {max(gaps)} days"


def _stream(text: str) -> str:
    return re.sub(r"[^A-Z ]+", " ", text.upper()).strip()


def pay_patterns(books: Books, definition: Definition) -> dict[str, tuple[str, str, list[Record]]]:
    skip = definition.wording["own_transfer"] + definition.wording["refund"]
    streams: dict[str, list[Record]] = defaultdict(list)
    for r in books.records:
        if not r.out and books.accounts[r.account].kind == "deposit" and not any(w in r.text.upper() for w in skip):
            streams[" ".join(_stream(r.text).split())].append(r)
    return {text: (*pattern_of(r.day for r in rows), rows) for text, rows in sorted(streams.items())}


# What each record counts as

def sort_uses(books: Books, definition: Definition, own_transfers: bool) -> Books:
    def says(r, what):
        text = r.text.upper()
        return any(w in text for w in definition.wording[what])

    use: dict[int, str] = {}
    for i, r in enumerate(books.records):
        if r.out:
            use[i] = "fee" if says(r, "overdraft_fee") else "spending"
        else:
            use[i] = "refund" if says(r, "refund") else "income"
    if own_transfers:
        regular = {id(r) for pattern, _, rows in pay_patterns(books, definition).values()
                   if pattern not in ("none", "irregular") for r in rows}
        for one, two in _transfer_pairs(books.records, use, regular):
            use[one] = use[two] = "transfer"
        for i, r in enumerate(books.records):
            if use[i] in ("income", "spending") and id(r) not in regular and says(r, "own_transfer"):
                use[i] = "transfer_not_proven"
    return Books(tuple(replace(r, use=use[i]) for i, r in enumerate(books.records)), books.accounts)


def _transfer_pairs(records, use, regular):
    by_cents: dict[int, tuple[list[int], list[int]]] = defaultdict(lambda: ([], []))
    for i, r in enumerate(records):
        if use[i] == "spending":
            by_cents[r.cents][0].append(i)
        elif use[i] == "income" and id(r) not in regular:
            by_cents[r.cents][1].append(i)
    for debits, credits in by_cents.values():
        # Pairing is one to one per pair of accounts, so both halves can never sit in the same account.
        free_out, free_in = set(debits), set(credits)
        routes = sorted({(records[d].account, records[c].account) for d in debits for c in credits
                         if records[d].account != records[c].account})
        for source, target in routes:
            left = [d for d in debits if d in free_out and records[d].account == source]
            right = [c for c in credits if c in free_in and records[c].account == target]
            for a, b in pair([(records[i].day, records[i].text) for i in left],
                             [(records[i].day, records[i].text) for i in right], TRANSFER_DAYS):
                free_out.discard(left[a])
                free_in.discard(right[b])
                yield left[a], right[b]


# The attributes

INCOME = ("income",)
SPENDING = ("spending", "fee")


def days_below_zero(books: Books, start: int, end: int) -> int | None:
    """Days on which any own deposit account closes below zero, walked back from the balance on the day of the fetch."""
    below: set[int] = set()
    net: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for r in books.records:
        if r.day >= start:
            net[r.account][r.day] += -r.cents if r.out else r.cents
    for a in books.accounts.values():
        if a.kind != "deposit":
            continue
        if a.balance is None:
            return None
        moves = net.get(a.id, {})
        balance = a.balance - sum(c for d, c in moves.items() if d > end)
        for day in range(end, start - 1, -1):
            if balance < 0:
                below.add(day)
            balance -= moves.get(day, 0)
    return len(below)


def calculate(books: Books, definition: Definition, fetched: date) -> dict[str, Value]:
    if not books.records:
        return {name: definition.no_number("no_records") for name in definition.attributes}
    history = fetched.toordinal() - min(r.day for r in books.records)
    totals: dict[str, tuple[int, int, list[int], int]] = {}
    values: dict[str, Value] = {}
    for name, a in definition.attributes.items():
        measure = a["measure"]
        if measure == "days_of_history":
            values[name] = Decimal(history)
            continue
        window = definition.window(a["window"], fetched)
        if history < window.needs:
            values[name] = definition.no_number("not_enough_history", have=history, need=window.needs)
            continue
        if measure == "days_below_zero":
            days = days_below_zero(books, window.start, window.end) if any(
                x.kind == "deposit" for x in books.accounts.values()) else None
            values[name] = definition.no_number("no_balance") if days is None else Decimal(days)
            continue
        if a["window"] not in totals:
            inside = [r for r in books.records if window.holds(r.day)]
            paid = [r.day for r in inside if r.use in INCOME]
            totals[a["window"]] = (sum(r.cents for r in inside if r.use in INCOME),
                                   sum(r.cents for r in inside if r.use in SPENDING),
                                   [sum(lo <= d <= hi for d in paid) for lo, hi in window.buckets],
                                   sum(r.use == "fee" for r in inside))
        income, spending, months, fees = totals[a["window"]]
        if measure == "average_income":
            values[name] = quotient(income, 100 * len(window.buckets))
        elif measure == "average_spending":
            values[name] = quotient(spending, 100 * len(window.buckets))
        elif measure == "months_with_income":
            values[name] = Decimal(sum(m > 0 for m in months))
        elif measure == "overdraft_fees":
            values[name] = Decimal(fees)
        else:
            cap = Decimal(str(a["cap"])).quantize(Decimal("0.01"))
            if income == 0:
                values[name] = Decimal("0.00")
            else:
                values[name] = cap if spending == 0 else min(cap, quotient(income, spending))
    return values


def weight(r: Record | None, name: str, definition: Definition, fetched: date, accounts: Mapping[str, Account]):
    """What one record brings to one attribute; two versions of a record move the number only if this differs."""
    a = definition.attributes[name]
    if r is None or a["measure"] == "days_of_history":
        return None
    window = definition.window(a["window"], fetched)
    if a["measure"] == "days_below_zero":
        known = accounts.get(r.account)
        return (r.account, r.day, r.out, r.cents) if r.day >= window.start and known and known.kind == "deposit" else None
    if not window.holds(r.day):
        return None
    earned, spent = r.use in INCOME, r.use in SPENDING
    if a["measure"] == "overdraft_fees":
        return 1 if r.use == "fee" else None
    if a["measure"] == "months_with_income":
        return next(i for i, (lo, hi) in enumerate(window.buckets) if lo <= r.day <= hi) if earned else None
    if (earned and a["measure"] != "average_spending") or (spent and a["measure"] != "average_income"):
        return earned, r.cents
    return None


def lender_answer(values: Mapping[str, Value], rule: dict) -> tuple[str, tuple[str, ...]]:
    income, below = values["average_income"], values["days_below_zero"]
    blank = tuple(f"no number: {n}" for n, v in (("average_income", income), ("days_below_zero", below)) if isinstance(v, NoNumber))
    if blank:
        return "none", blank
    failed = (() if income >= Decimal(rule["min_income"]) else ("average_income",)) + (
        () if below <= rule["max_days_below_zero"] else ("days_below_zero",))
    return ("no" if failed else "yes"), failed
