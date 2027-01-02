"""Compares bank and books, finds every cause that adds up, and says whether the price of one share may go out."""

from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal
from itertools import product

from . import causes
from .book import EVENTS, ZERO, Line, Month, delivery_day, month  # noqa: F401  (month is part of this interface)
from .causes import Part

ONE_CENT = Decimal("0.01")
MOST_LINES = 8  # a difference with more unexplained lines than this goes to the accountant untried


@dataclass(frozen=True)
class Candidate:
    parts: tuple[Part, ...]
    effect: Decimal  # on the price of one share, unrounded
    proposed: bool = False

    @property
    def causes(self) -> tuple[str, ...]:
        return tuple(sorted({p.cause for p in self.parts}, key=causes.ORDER.index))

    @property
    def entry(self):
        return tuple(posting for part in self.parts for posting in part.entry)

    @property
    def bank_wrong(self) -> bool:
        return any(p.bank_wrong for p in self.parts)


@dataclass(frozen=True)
class Assistant:
    verdict: str  # accepted | rejected | unexplained | silent
    note: str = ""


@dataclass(frozen=True)
class Difference:
    number: int
    kind: str  # money | shares | dividend | price
    security: str
    events: tuple[Line, ...]  # the lines that found no partner
    others: tuple[Line, ...]  # holdings and twins shown with them
    gap_money: Decimal  # bank minus books
    gap_shares: Decimal
    gap_price: Decimal
    status: str  # explained | asked | open
    candidates: tuple[Candidate, ...]
    at_most: Decimal  # on the price, when nothing is known
    late: bool
    assistant: Assistant

    @property
    def cited(self) -> tuple[str, ...]:
        seen = [x.id for x in (*self.events, *self.others)]
        seen += [x.id for c in self.candidates for p in c.parts for x in p.lines]
        return tuple(dict.fromkeys(sorted(seen, key=lambda i: (i.split()[0], int(i.split()[1])))))


@dataclass(frozen=True)
class Result:
    month: Month
    differences: tuple[Difference, ...]
    returned: tuple[tuple[Line, Line], ...]  # payments that came back the same day
    price: Decimal  # from the books as they stand
    bank_money: Decimal
    books_money: Decimal


def cents(value: Decimal) -> Decimal:
    return (value * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)


# ---- comparing ----------------------------------------------------------------------------------------------------

def _returns(lines: list[Line]) -> tuple[list[Line], list[tuple[Line, Line]]]:
    left, pairs = sorted(lines, key=lambda x: x.content), []
    for line in list(left):
        if line not in left or line.kind != "money" or not line.ref or line.amount >= 0:
            continue
        back = next((x for x in left if x.kind == "money" and x.ref == line.ref and x.date == line.date
                     and x.amount == -line.amount), None)
        if back:
            left.remove(line)
            left.remove(back)
            pairs.append((line, back))
    return left, pairs


def _same_thing(bank: Line, books: Line) -> bool:
    if (bank.kind, bank.security, bank.shares) != (books.kind, books.security, books.shares):
        return False
    if bank.ref and books.ref and bank.ref != books.ref:
        return False
    # The bank cannot deliver or pay out on a trade or dividend before the books know of it.
    return bank.kind not in ("trade", "dividend") or bank.date >= books.date


def _days_apart(bank: Line, books: Line) -> int:
    """From the day the bank line should have come: for a trade that is the delivery day, not the trade day."""
    expected = delivery_day(books.date) if books.kind == "trade" else books.date
    return abs((bank.date - expected).days)


def _match(bank: list[Line], books: list[Line]) -> tuple[list[Line], list[Line]]:
    bank, books = sorted(bank, key=lambda x: x.content), sorted(books, key=lambda x: x.content)
    for need_ref in (True, False):
        pairs = sorted(
            ((_days_apart(a, b), a.content, b.content, i, j)
             for i, a in enumerate(bank) for j, b in enumerate(books)
             if a.amount == b.amount and _same_thing(a, b) and (not need_ref or (a.ref and a.ref == b.ref))),
        )
        gone_a, gone_b = set(), set()
        for *_, i, j in pairs:
            if i not in gone_a and j not in gone_b:
                gone_a.add(i)
                gone_b.add(j)
        bank = [x for i, x in enumerate(bank) if i not in gone_a]
        books = [x for j, x in enumerate(books) if j not in gone_b]
    return bank, books


def _holdings(lines: tuple[Line, ...]) -> dict[str, Line]:
    return {x.security: x for x in lines if x.kind == "holding"}


def _groups(m: Month) -> tuple[list[dict], list[tuple[Line, Line]]]:
    sides, returned = {}, []
    for side in ("bank", "books"):
        events = [x for x in m.side(side) if x.kind in EVENTS]
        sides[side], pairs = _returns(events)
        returned += pairs
    bank, books = _match(sides["bank"], sides["books"])

    groups: dict[tuple, dict] = {}

    def group(kind, security, ref_or_line) -> dict:
        return groups.setdefault((kind, security, ref_or_line), {"kind": kind, "security": security, "events": []})

    for line in (*bank, *books):
        if line.kind == "dividend":
            group("dividend", line.security, "")["events"].append(line)
        elif line.kind in ("trade", "split"):
            group("shares", line.security, "")["events"].append(line)
        else:
            group("money", "", line.ref or line.content + (line.number,))["events"].append(line)

    held_bank, held_books = _holdings(m.bank), _holdings(m.books)
    for security in sorted(held_bank.keys() | held_books.keys()):
        a, b = held_bank.get(security), held_books.get(security)
        gap = (a.shares if a else ZERO) - (b.shares if b else ZERO)
        holdings = [x for x in (a, b) if x]
        if gap:
            group("shares", security, "")
        if ("shares", security, "") in groups:
            groups["shares", security, ""].update(holdings=holdings, gap_shares=gap)
        if a and b and a.price != b.price:
            group("price", security, "").update(holdings=holdings, gap_price=a.price - b.price)
    return [groups[k] for k in sorted(groups, key=str)], returned


# ---- causes -------------------------------------------------------------------------------------------------------

def _identical(a: Line, b: Line) -> bool:
    """One reference is one thing, whatever day it was entered; without one, only the same day counts."""
    if (a.side, a.kind, a.security, a.shares, a.amount) != (b.side, b.kind, b.security, b.shares, b.amount):
        return False
    if a.ref and b.ref:
        return a.ref == b.ref
    return a.date == b.date


def _units(events: list[Line]) -> list[tuple[Line, ...]]:
    """A dividend paid short belongs together with the books' line for it; everything else stands alone."""
    left = sorted(events, key=lambda x: x.content)
    units = []
    for bank in [x for x in left if x.side == "bank" and x.kind == "dividend"]:
        books = next((x for x in left if x.side == "books" and _same_thing(bank, x) and bank.amount < x.amount), None)
        if books:
            left.remove(bank)
            left.remove(books)
            units.append((bank, books))
    return units + [(x,) for x in left]


def _options(m: Month, unit: tuple[Line, ...]) -> list[Part]:
    if len(unit) == 2:
        return [causes.cost_kept_back(*unit)] if unit[1].due and unit[1].due <= m.month_end else []
    line = unit[0]
    twins = [x for x in m.side(line.side) if x != line and _identical(line, x)]
    # Two lines with one reference are one thing: the second can only be a repeat of the first.
    repeat = any(line.ref and x.ref == line.ref for x in twins)
    found = [causes.trade_not_settled(m, line), causes.dividend_not_paid(m, line)]
    if not repeat:
        found += causes.set_aside_payment(m, line)
        found.append(causes.cost_not_set_aside(m, line))
    found.append(causes.split_one_side(m, line))
    if twins:
        found.append(causes.booked_twice(m, line))
    return [part for part in found if part]


def _allowed(m: Month, parts: tuple[Part, ...]) -> bool:
    """Of two or more identical entries at least one is real, and one debt set aside is paid once."""
    repeats = [p.lines[0] for p in parts if p.cause == "booked_twice"]
    for line in repeats:
        alike = [x for x in m.side(line.side) if _identical(line, x)]
        if sum(any(_identical(line, r) for r in [other]) for other in repeats) >= len(alike):
            return False
    paid = [p.lines[1] for p in parts if p.cause == "set_aside_payment"]
    return len(paid) == len(set(paid))


def _candidates(m: Month, group: dict) -> list[Candidate]:
    if group["kind"] == "price":
        holdings = {x.side: x for x in group["holdings"]}
        part = causes.old_price(m, holdings["bank"], holdings["books"])
        return [_candidate(m, (part,))] if part else []
    events = group["events"]
    # Rebuild: the lines must add up to the difference, shares to the share and money to the cent.
    if not events or len(events) > MOST_LINES:
        return []
    if group["kind"] == "shares" and _net(events, "shares") != group.get("gap_shares", ZERO):
        return []
    options = [_options(m, unit) for unit in _units(events)]
    found: dict[tuple, Candidate] = {}
    for parts in product(*options):
        if _allowed(m, parts):
            key = tuple(sorted((p.cause, tuple(x.content[:-1] for x in p.lines)) for p in parts))
            found.setdefault(key, _candidate(m, parts))
    return sorted(found.values(), key=lambda c: ([causes.ORDER.index(x) for x in c.causes], c.effect))


def _candidate(m: Month, parts: tuple[Part, ...]) -> Candidate:
    worth = sum((causes.worth_change(p.entry) for p in parts), ZERO)
    return Candidate(parts, worth / m.shares_out)


def _net(lines, field: str) -> Decimal:
    return sum(((1 if x.side == "bank" else -1) * getattr(x, field) for x in lines), ZERO)


# ---- the assistant's answer ----------------------------------------------------------------------------------------

def _money_text(value: Decimal) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def _check_answer(m: Month, group: dict, entry: dict, found: list[Candidate]) -> tuple[Assistant, list[Candidate]]:
    cited = [str(i) for i in entry.get("lines", [])]
    missing = [i for i in cited if m.line(i) is None]
    if missing:
        return Assistant("rejected", f"It cites {missing[0]}, and there is no such line."), found
    said = {str(c) for c in entry.get("causes", [])}
    if not said:
        return Assistant("unexplained", "It said that none of the causes explains this."), found
    lines = [m.line(i) for i in dict.fromkeys(cited)]
    if group["kind"] == "price":
        if not set(group["holdings"]) <= set(lines):
            return Assistant("rejected", "It does not cite the price on both sides."), found
    else:
        events = group["events"]
        named = [x for x in lines if x in events]
        # Of two identical entries either one may be cited; only one of them found no partner.
        for line in [x for x in lines if x not in events]:
            twin = next((e for e in events if e not in named and _identical(line, e)), None)
            if twin:
                named.append(twin)
        money, shares = _net(named, "amount"), _net(named, "shares")
        gap_money, gap_shares = _net(events, "amount"), _net(events, "shares")
        if money != gap_money:
            return Assistant("rejected", f"Its lines add up to {_money_text(money)}; the difference is "
                                         f"{_money_text(gap_money)}."), found
        if shares != gap_shares:
            return Assistant("rejected", f"Its lines add up to {shares:,} shares; the difference is "
                                         f"{gap_shares:,}."), found
    for i, candidate in enumerate(found):
        if set(candidate.causes) == said:
            found = [*found]
            found[i] = replace(candidate, proposed=True)
            return Assistant("accepted"), found
    return Assistant("rejected", "The cause it names does not fit these lines."), found


def _assign(answer: dict | None, groups: list[dict]) -> dict[int, dict]:
    """Each entry of the answer goes to the difference it shares the most lines with."""
    taken: dict[int, dict] = {}
    for entry in (answer or {}).get("differences", []):
        cited = {str(i) for i in entry.get("lines", [])}

        def shared(g, cited=cited):
            return (sum(x.id in cited for x in g["events"]), sum(x.id in cited for x in g.get("holdings", [])))

        best = max(range(len(groups)), key=lambda i: shared(groups[i]), default=None)
        if best is not None and shared(groups[best]) != (0, 0):
            taken.setdefault(best, entry)
    return taken


# ---- the run ------------------------------------------------------------------------------------------------------

def _at_most(m: Month, group: dict) -> Decimal:
    if group["kind"] == "price":
        held = next(x for x in group["holdings"] if x.side == "books")
        return abs(group["gap_price"] * held.shares) / m.shares_out
    money = abs(_net(group["events"], "amount"))
    shares = abs(group.get("gap_shares", ZERO) * causes._price(m, group["security"])) if group["security"] else ZERO
    return max(money, shares) / m.shares_out


def books_price(m: Month) -> Decimal:
    money = sum((x.amount for x in m.books if x.kind in ("money", "trade", "dividend", "opening_cash")), ZERO)
    held = sum((x.shares * x.price for x in m.books if x.kind == "holding"), ZERO)
    owed = sum((x.amount for x in m.books if x.kind == "set_aside"), ZERO)
    return (money + held - owed) / m.shares_out


def analyse(m: Month, answer: dict | None = None) -> Result:
    groups, returned = _groups(m)
    for group in groups:
        group.setdefault("events", [])
    entries = _assign(answer, groups)
    differences = []
    for index, group in enumerate(groups):
        found = _candidates(m, group)
        if index in entries:
            assistant, found = _check_answer(m, group, entries[index], found)
        else:
            assistant = Assistant("silent", "It did not mention this difference.")
        events = tuple(group["events"])
        status = "open" if not found else "explained" if len(found) == 1 else "asked"
        late = any(x.side == "books" and x.kind in ("trade", "dividend") and
                   (delivery_day(x.date) if x.kind == "trade" else x.due) <= m.month_end for x in events)
        differences.append(Difference(
            0, group["kind"], group["security"], events, tuple(group.get("holdings", ())),
            _net(events, "amount"), group.get("gap_shares", ZERO), group.get("gap_price", ZERO), status,
            tuple(found), _at_most(m, group), late and status == "open", assistant,
        ))
    rank = {"asked": 0, "open": 1, "explained": 2}

    def first(d: Difference):
        size = max((abs(c.effect) for c in d.candidates), default=d.at_most)
        return (rank[d.status], -size, d.kind, d.security, sorted(x.content for x in (*d.events, *d.others)))

    differences = tuple(replace(d, number=i) for i, d in enumerate(sorted(differences, key=first), 1))
    closing = {side: next((x.amount for x in m.side(side) if x.kind == "closing_cash"), ZERO)
               for side in ("bank", "books")}
    return Result(m, differences, tuple(returned), books_price(m), closing["bank"], closing["books"])


# ---- the price rule ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    hold: bool
    price: Decimal  # with every proven and chosen correction, unrounded
    move: Decimal  # the most the open and asked differences could still move it
    sentence: str
    unsettled: tuple[int, ...]


def _count(n: int, one: str = "difference") -> str:
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"]
    return f"{words[n] if n < len(words) else n} {one}{'' if n == 1 else 's'}"


def dollars(value: Decimal) -> str:
    return f"${value.quantize(ONE_CENT, ROUND_HALF_UP):,.2f}"


def judge(result: Result, choices: dict[int, str]) -> Verdict:
    """choices: difference number -> "1" or "2" (a cause), or "neither" (the accountant's)."""
    price, up, down = result.price, ZERO, ZERO
    asked, open_, handed = [], [], []
    for d in result.differences:
        choice = choices.get(d.number) if d.status == "asked" else None
        if d.status == "explained":
            price += d.candidates[0].effect
        elif choice and choice.isdigit() and 1 <= int(choice) <= len(d.candidates):
            price += d.candidates[int(choice) - 1].effect
        elif d.status == "asked" and choice != "neither":
            effects = [ZERO, *(c.effect for c in d.candidates)]
            up += max(effects)
            down -= min(effects)
            asked.append(d)
        else:
            up += d.at_most
            down += d.at_most
            (handed if choice == "neither" else open_).append(d)
    move = max(up, down)
    unsettled = (*asked, *handed, *open_)
    hold = move >= ONE_CENT
    if not hold:
        sentence = f"The price may go out at {dollars(price)}."
        if unsettled:
            verb = "is" if len(unsettled) == 1 else "are"
            sentence += (f" {_count(len(unsettled))} {verb} still not settled, but all together could move it by "
                         "less than one cent.")
    else:
        parts = []
        if len(asked) == 1 and len(asked[0].candidates) >= 2:
            first, second = (price + c.effect for c in asked[0].candidates[:2])
            many = len(asked[0].candidates)
            causes_word = "two" if many == 2 else str(many)
            line = f"One difference has {causes_word} possible causes"
            if dollars(first) != dollars(second):
                line += f": with one the price is {dollars(first)}, with the other {dollars(second)}"
            parts.append(line + ".")
        elif asked:
            parts.append(f"{_count(len(asked))} have more than one possible cause.")
        if handed:
            verb = "is" if len(handed) == 1 else "are"
            parts.append(f"{_count(len(handed))} {verb} with the accountant.")
        if open_:
            verb = "is" if len(open_) == 1 else "are"
            parts.append(f"{_count(len(open_))} {verb} not explained.")
        if handed or open_:
            parts.append(f"Together they could move the price by {cents(move)} cents a share.")
        sentence = "Hold the price. " + " ".join(parts)
    return Verdict(hold, price, move, sentence, tuple(d.number for d in unsettled))
