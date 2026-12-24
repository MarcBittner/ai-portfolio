"""Which differences between two record sets moved a number, and by how much each."""
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction
from itertools import combinations
from math import factorial, floor

from .attributes import Account, Books, Record
from .matching import pair
from .values import NoNumber, Value

PAIR_DAYS = 4
JOIN_DAYS = 5
SHORTER_BY = 31

# id: (words for the page, the importer rule that removes it, or None)
SUPPLIER_CAUSES = {
    "own_transfer": ("Moving money between a person's own accounts counts as income", "own_transfers"),
    "direction": ("Money out is read as money in, or the other way round", "direction"),
    "pending_twice": ("One payment counts twice, once while pending and once when posted", "join_pending"),
    "missing_account": ("An account is missing or cannot be used in one of the two files", None),
    "short_history": ("The new file does not go back far enough", None),
    "other": ("A record is in only one file, or has another date or amount", None),
}
DEFINITION_CAUSES = {
    "window_kind": ("The window starts and ends on other days", None),
    "window_length": ("The window has another length", None),
    "history_needed": ("Another number of days of history is needed", None),
    "other_definition": ("Something else in the definition differs", None),
}


@dataclass
class Difference:
    common: list[Record] = field(default_factory=list)
    before: dict[str, list[Record]] = field(default_factory=lambda: defaultdict(list))
    after: dict[str, list[Record]] = field(default_factory=lambda: defaultdict(list))
    rows: list[tuple[str, Record | None, Record | None]] = field(default_factory=list)
    accounts: dict[str, Account] = field(default_factory=dict)
    account_changes: list[tuple[str, Account | None, Account | None]] = field(default_factory=list)

    def add(self, cause: str, old: Record | None, new: Record | None) -> None:
        self.rows.append((cause, old, new))
        if old:
            self.before[cause].append(old)
        if new:
            self.after[cause].append(new)

    @property
    def causes(self) -> list[str]:
        found = {r[0] for r in self.rows} | {c[0] for c in self.account_changes}
        return [c for c in SUPPLIER_CAUSES if c in found]

    def books(self, switched: Iterable[str]) -> Books:
        """The old record set with only these causes carried over from the new one."""
        switched = set(switched)
        records = list(self.common)
        for cause in self.causes:
            records += (self.after if cause in switched else self.before)[cause]
        accounts = dict(self.accounts)
        for cause, old, new in self.account_changes:
            chosen = new if cause in switched else old
            if chosen:
                accounts[chosen.id] = chosen
        return Books(tuple(records), accounts)


def _pairs(old: list[Record], new: list[Record], flipped: bool) -> list[tuple[Record, Record]]:
    groups: dict[tuple[int, bool], tuple[list[Record], list[Record]]] = defaultdict(lambda: ([], []))
    for r in old:
        groups[r.cents, r.out][0].append(r)
    for r in new:
        groups[r.cents, r.out != flipped][1].append(r)
    return [(a[i], b[j]) for a, b in groups.values() if a and b
            for i, j in pair([(r.day, r.text) for r in a], [(r.day, r.text) for r in b], PAIR_DAYS)]


def pair_accounts(old: Books, new: Books) -> dict[str, str]:
    """New account id to old account id: by the last digits shown, else by id, else by the most records in common."""
    left, right = dict(old.accounts), dict(new.accounts)
    found: dict[str, str] = {}

    def take(rule):
        for b in list(right.values()):
            for a in list(left.values()):
                if a.kind == b.kind and rule(a, b):
                    found[b.id] = a.id
                    del left[a.id], right[b.id]
                    break

    take(lambda a, b: a.mask and a.mask == b.mask)
    take(lambda a, b: a.id == b.id)
    records = {id(books): defaultdict(list) for books in (old, new)}
    for books in (old, new):
        for r in books.records:
            records[id(books)][r.account].append(r)
    scored = []
    for a in left.values():
        for b in right.values():
            if a.kind == b.kind and not (a.mask and b.mask):
                x, y = records[id(old)][a.id], records[id(new)][b.id]
                scored.append((max(len(_pairs(x, y, False)), len(_pairs(x, y, True))), a.id, b.id))
    for score, a, b in sorted(scored, key=lambda s: (-s[0], s[1], s[2])):
        if score and a in left and b in right:
            found[b] = a
            del left[a], right[b]
    return found


def compare_books(old: Books, new: Books) -> Difference:
    d = Difference()
    names = pair_accounts(old, new)
    known_as = {b: names.get(b, b if b not in old.accounts else f"new:{b}") for b in new.accounts}
    new_accounts = {known_as[b]: replace(a, id=known_as[b]) for b, a in new.accounts.items()}
    records = [replace(r, account=known_as[r.account]) for r in new.records]
    paired_accounts = set(names.values())

    for key in dict.fromkeys([*old.accounts, *new_accounts]):
        a, b = old.accounts.get(key), new_accounts.get(key)
        if a and b and a.balance == b.balance:
            d.accounts[key] = a
        elif a and b:
            d.account_changes.append(("other", a, b))
        else:
            d.account_changes.append(("missing_account", a, b))

    left_over_old: list[Record] = []
    left_over_new: list[Record] = []
    for key in dict.fromkeys([*old.accounts, *new_accounts]):
        x, y = [r for r in old.records if r.account == key], [r for r in records if r.account == key]
        if key not in paired_accounts:
            left_over_old += x
            left_over_new += y
            continue
        straight, turned = _pairs(x, y, False), _pairs(x, y, True)
        # A whole account read backwards still has a few equal amounts that fit by chance, so the larger pairing goes first.
        backwards = len(turned) > len(straight)
        for flipped in (backwards, not backwards):
            found = _pairs(x, y, flipped)
            done = {id(r) for p in found for r in p}
            x, y = [r for r in x if id(r) not in done], [r for r in y if id(r) not in done]
            for a, b in found:
                _sort_pair(d, a, b)
        left_over_old += x
        left_over_new += y

    starts = [min((r.day for r in rows), default=None) for rows in (old.records, records)]
    short = None not in starts and starts[1] - starts[0] >= SHORTER_BY
    for r in left_over_old:
        if short and r.day < starts[1]:
            d.add("short_history", r, None)
        else:
            d.add("other" if r.account in paired_accounts else "missing_account", r, None)
    twins: dict[tuple, list[Record]] = defaultdict(list)
    for r in records:
        twins[r.account, r.cents, r.out].append(r)
    for r in left_over_new:
        double = any(t is not r and (t.pending or r.pending) and abs(t.day - r.day) <= JOIN_DAYS
                     for t in twins[r.account, r.cents, r.out])
        d.add("pending_twice" if double else "other" if r.account in paired_accounts else "missing_account", None, r)
    return d


def _sort_pair(d: Difference, a: Record, b: Record) -> None:
    transfers = ("transfer", "transfer_not_proven")
    if a.out != b.out:
        d.add("direction", a, b)
    elif a.use != b.use and (a.use in transfers) != (b.use in transfers):
        d.add("own_transfer", a, b)
    elif a.day != b.day or (a.use != b.use and a.use not in transfers):
        d.add("other", a, b)
    else:
        d.common.append(a)


# Shares

def subsets(names: list[str]):
    """Every combination, smallest first."""
    for size in range(len(names) + 1):
        yield from (frozenset(c) for c in combinations(names, size))


def share_out(names: list[str], worth: Callable[[frozenset], Decimal]) -> dict[str, Decimal]:
    """Each cause's average effect over all orders, in hundredths that add up to the whole change exactly."""
    n = len(names)
    at = {s: int(worth(s) * 100) for s in subsets(names)}
    exact = {}
    for name in names:
        exact[name] = sum((Fraction(factorial(len(s)) * factorial(n - len(s) - 1), factorial(n)) * (at[s | {name}] - at[s])
                           for s in at if name not in s), Fraction(0))
    whole = {name: floor(x) for name, x in exact.items()}
    missing = at[frozenset(names)] - at[frozenset()] - sum(whole.values())
    for name in sorted(names, key=lambda k: (whole[k] - exact[k], names.index(k)))[:missing]:
        whole[name] += 1
    return {name: (Decimal(units) / 100).quantize(Decimal("0.01")) for name, units in whole.items()}


def smallest_set(names: list[str], reached: Callable[[frozenset], bool]) -> list[str]:
    return next(([n for n in names if n in s] for s in subsets(names) if reached(s)), list(names))


def explain_value(names: list[str], worth: Callable[[frozenset], Value]) -> dict:
    start, end = worth(frozenset()), worth(frozenset(names))
    if isinstance(start, NoNumber) or isinstance(end, NoNumber):
        return {"kind": "vanishes", "shares": [], "causes": smallest_set(names, lambda s: _same_kind(worth(s), end))}
    if any(isinstance(worth(s), NoNumber) for s in subsets(names)):
        return {"kind": "together", "shares": [], "causes": list(names)}
    shares = {k: v for k, v in share_out(names, worth).items() if v}
    return {"kind": "shares", "shares": [{"cause": k, "share": str(v)} for k, v in shares.items()], "causes": list(shares)}


def _same_kind(a: Value, b: Value) -> bool:
    if isinstance(a, NoNumber) and isinstance(b, NoNumber):
        return a.code == b.code
    return isinstance(a, NoNumber) == isinstance(b, NoNumber)
