"""Replays a month of spend through sync rules, tests the result against the sources, and turns the difference into journal entries."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from .model import CLEARING, EQUIPMENT, PREPAID, SUSPENSE, TRIP_ACCOUNT, Book, Booking, Card, Line, Rules

TRAVEL_KINDS = {"airline": "flight", "hotel": "hotel", "car rental": "car"}
MATCH_DAYS = 5
CAUSES = ("trip_twice", "run_twice", "missing", "team", "unmapped", "cancelled", "later_trip", "equipment", "account", "period", "amount")


def month(day: date) -> str:
    return day.strftime("%Y-%m")


class Teams:
    """Who was on which team on a given day. Before the first record the first team counts."""

    def __init__(self, book: Book):
        self.moves = defaultdict(list)
        for m in sorted(book.people, key=lambda m: m.start):
            self.moves[m.person].append(m)

    def on(self, person: str, day: date) -> str:
        moves = self.moves[person]
        return next((m.team for m in reversed(moves) if m.start <= day), moves[0].team)


def pairs(book: Book) -> dict[str, str]:
    """Card charge to the booking it paid for: same person, same kind of travel, same cents, at most 5 days apart, each used once."""
    if book._pairs is not None:
        return book._pairs
    alike = defaultdict(list)
    for b in book.bookings:
        alike[b.person, b.kind, b.amount].append(b)
    candidates = sorted((abs((c.date - b.date).days), c.date, c.id, b.id) for c in book.cards
                        for b in alike[c.person, TRAVEL_KINDS.get(c.kind), c.amount] if abs((c.date - b.date).days) <= MATCH_DAYS)
    out, used = {}, set()
    for _, _, card, booking in candidates:
        if card not in out and booking not in used:
            out[card] = booking
            used.add(booking)
    book._pairs = out
    return out


def replay(book: Book, rules: Rules) -> list[Line]:
    """What the sync would post for every charge and booking under these rules."""
    matched = pairs(book) if rules.double == "matched" else {}
    teams, out = Teams(book), []

    def team(item: Card | Booking) -> str:
        if rules.team == "tool":
            return item.team
        return teams.on(item.person, book.today if rules.team == "hr_today" else item.date)

    def post(item: Card | Booking, account: str):
        out.append(Line(ref=item.id, key=f"src:{item.id}" if rules.key == "source" else "", run="replay", period=month(item.date),
                        account=account, team=team(item), amount=item.amount))

    for c in book.cards:
        if c.id in matched or (rules.double == "travel_merchants" and c.kind in TRAVEL_KINDS):
            continue
        large = c.kind == "hardware" and c.amount >= book.equipment_limit
        post(c, EQUIPMENT if large and rules.equipment == "limit" else rules.merchants.get(c.merchant, SUSPENSE))
    for b in book.bookings:
        if b.cancelled and rules.cancelled == "reverse":
            continue
        later = month(b.travel) > month(b.date)
        post(b, PREPAID if later and rules.later_trips == "prepaid" else TRIP_ACCOUNT[b.kind])
    return out


@dataclass
class Purchase:
    """One real purchase, seen by one or two systems, and what the ledger should say about it."""
    refs: list[str]
    main: Card | Booking
    amount: int
    team: str
    account: str | None


def purchases(book: Book) -> list[Purchase]:
    matched = pairs(book)
    card_of = {b: c for c, b in matched.items()}
    teams, out = Teams(book), []
    for b in book.bookings:
        later = month(b.travel) > month(b.date)
        out.append(Purchase([b.id] + ([card_of[b.id]] if b.id in card_of else []), b, 0 if b.cancelled else b.amount,
                            teams.on(b.person, b.date), PREPAID if later else TRIP_ACCOUNT[b.kind]))
    for c in book.cards:
        if c.id not in matched:
            out.append(Purchase([c.id], c, c.amount, teams.on(c.person, c.date), None))
    return out


def test(book: Book, lines: list[Line]) -> list[dict]:
    """Every purchase against the ledger. This never reads the sync rules. It does share pairs() with the rule "matched":
    a card charge and a booking that pairs() misses are two purchases here and there."""
    by_ref = defaultdict(list)
    for line in lines:
        if line.account != CLEARING:
            by_ref[line.ref].append(line)
    active = {a.id for a in book.accounts if a.active}
    amounts = {x.id: x.amount for x in [*book.cards, *book.bookings]}
    breaks = []

    def add(cause: str, p: Purchase, amount: int, **more):
        breaks.append({"cause": cause, "ref": p.main.id, "refs": p.refs, "amount": amount, "period": month(p.main.date), **more})

    for p in purchases(book):
        mine = {ref: by_ref[ref] for ref in p.refs}
        net = {ref: sum(x.amount for x in ls) for ref, ls in mine.items()}
        total = sum(net.values())
        if isinstance(p.main, Booking) and p.main.cancelled:
            if total:
                add("cancelled", p, total)
            continue
        if total != p.amount:
            if not total:
                add("missing", p, -p.amount)
                continue
            extra = total - p.amount
            for ref in p.refs:
                if net[ref] and net[ref] != amounts[ref] and net[ref] % amounts[ref] == 0 and net[ref] // amounts[ref] > 1:
                    add("run_twice", p, net[ref] - amounts[ref], line=ref)
                    extra -= net[ref] - amounts[ref]
            if extra:
                add("trip_twice" if len([r for r in p.refs if net[r]]) > 1 else "amount", p, extra)
        held = defaultdict(int)
        for ls in mine.values():
            for x in ls:
                held[x.account, x.team] += x.amount
        held = {k: v for k, v in held.items() if v}
        wrong_team = sum(v for (_, team), v in held.items() if team != p.team)
        if wrong_team:
            add("team", p, wrong_team, now=sorted({t for (_, t) in held if t != p.team}), right=p.team)
        for account, amount in ((a, v) for (a, _), v in held.items()):
            if account == SUSPENSE:
                add("unmapped", p, amount)
            elif p.account == PREPAID and account in TRIP_ACCOUNT.values():
                add("later_trip", p, amount)
            elif isinstance(p.main, Card) and p.main.kind == "hardware" and (account == EQUIPMENT) != (p.main.amount >= book.equipment_limit):
                add("equipment", p, amount, now=[account])
            elif account not in active or (p.account and account != p.account):
                add("account", p, amount, now=[account])
        right, months = max(month(p.main.date), book.period), defaultdict(int)
        for ls in mine.values():
            for x in ls:
                months[max(x.period, book.period)] += x.amount
        if astray := {m: v for m, v in months.items() if v and m != right}:
            add("period", p, sum(astray.values()), now=sorted(astray), right=right)
    return breaks


def corrections(book: Book, wanted: list[Line]) -> list[dict]:
    """One balanced entry for each purchase and month whose ledger lines differ from the replay. A locked month is corrected in the open one."""
    now, then = defaultdict(int), defaultdict(int)
    for line in book.ledger:
        if line.account != CLEARING:
            now[line.ref, max(line.period, book.period), line.account, line.team] += line.amount
    for line in wanted:
        then[line.ref, max(line.period, book.period), line.account, line.team] += line.amount
    earlier = Counter(ref for ref, _ in {(line.ref, line.key) for line in book.ledger if line.key.startswith("fix:")})
    dates = {x.id: x.date for x in [*book.cards, *book.bookings]}
    by_ref = defaultdict(list)
    for spot in sorted(set(now) | set(then)):
        if change := then[spot] - now[spot]:
            by_ref[spot[:2]].append((spot[2], spot[3], change))
    out = []
    for (ref, period), changes in sorted(by_ref.items(), key=lambda x: (dates[x[0][0]], *x[0])):
        home = month(dates[ref])
        earlier[ref] += 1
        net = sum(x[2] for x in changes)
        lines = [{"account": a, "team": t, "amount": v} for a, t, v in changes]
        if net:
            lines.append({"account": CLEARING, "team": changes[0][1], "amount": -net})
        # Sent again, the same correction has the same key. A later, different correction of this purchase has the next number.
        out.append({"ref": ref, "key": f"fix:{ref}:{earlier[ref]}", "period": period, "locked": home if home < book.period else None, "net": net, "lines": lines})
    return out


def as_lines(entries: list[dict], run: str) -> list[Line]:
    return [Line(ref=e["ref"], key=e["key"], run=run, period=e["period"], **x) for e in entries for x in e["lines"]]


def post(book: Book, entries: list[dict], run: str, drop_after: int | None = None) -> dict:
    """Sends a batch, entry by entry. An entry whose key is in the ledger is skipped, so a run that broke off can be repeated."""
    there = {line.key for line in book.ledger if line.key}
    ledger, sent, skipped = list(book.ledger), 0, 0
    for n, e in enumerate(entries):
        if drop_after is not None and n >= drop_after:
            return {"ledger": ledger, "sent": sent, "skipped": skipped, "left": len(entries) - n, "dropped": True}
        if e["key"] in there:
            skipped += 1
            continue
        ledger += as_lines([e], run)
        there.add(e["key"])
        sent += 1
    return {"ledger": ledger, "sent": sent, "skipped": skipped, "left": 0, "dropped": False}


def spend(book: Book, lines: list[Line]) -> int:
    kinds = {a.id: a.kind for a in book.accounts}
    return sum(x.amount for x in lines if x.period == book.period and kinds[x.account] == "expense")


def earlier_spend(book: Book, lines: list[Line]) -> int:
    """The part of the month's spend that belongs to purchases of earlier, locked months."""
    dates = {x.id: x.date for x in [*book.cards, *book.bookings]}
    return spend(book, [x for x in lines if month(dates[x.ref]) < book.period])


def by_team(book: Book, lines: list[Line]) -> dict[str, int]:
    kinds = {a.id: a.kind for a in book.accounts}
    out = defaultdict(int)
    for x in lines:
        if x.period == book.period and kinds[x.account] == "expense":
            out[x.team] += x.amount
    return dict(out)


def rehearse(book: Book, rules: Rules) -> dict:
    wanted = replay(book, rules)
    entries = corrections(book, wanted)
    after = [*book.ledger, *as_lines(entries, "rehearsal")]
    return {"breaks": test(book, wanted), "entries": entries, "after": after, "safe_to_repeat": rules.key == "source"}


def summary(book: Book) -> dict:
    now = test(book, book.ledger)
    trial = rehearse(book, book.draft)
    before = {(b["cause"], b["ref"]) for b in now}
    fresh = [b for b in trial["breaks"] if (b["cause"], b["ref"]) not in before]
    teams = by_team(book, book.ledger), by_team(book, trial["after"])
    return {
        "now": {"spend": spend(book, book.ledger), "earlier": earlier_spend(book, book.ledger), "breaks": now},
        "trial": {"spend": spend(book, trial["after"]), "earlier": earlier_spend(book, trial["after"]), "breaks": trial["breaks"], "fresh": fresh,
                  "entries": trial["entries"], "safe_to_repeat": trial["safe_to_repeat"]},
        "teams": [{"team": t, "now": teams[0].get(t, 0), "then": teams[1].get(t, 0)} for t in sorted({*teams[0], *teams[1]})],
        "ready": not trial["breaks"] and trial["safe_to_repeat"],
        "options": options(book),
        "unmapped": unmapped(book),
    }


CHOICES = {"double": ("none", "travel_merchants", "matched"), "team": ("tool", "hr_today", "hr_on_date"), "key": ("none", "source"),
           "cancelled": ("ignore", "reverse"), "later_trips": ("expense", "prepaid"), "equipment": ("merchant", "limit")}
RULE_CAUSES = {"double": ("trip_twice", "missing"), "team": ("team",), "cancelled": ("cancelled",), "later_trips": ("later_trip",), "equipment": ("equipment",)}


def options(book: Book) -> dict:
    """What each setting of each rule leaves wrong, with the other rules as they stand in the draft."""
    out = {}
    for rule, causes in RULE_CAUSES.items():
        out[rule] = {}
        for choice in CHOICES[rule]:
            left = [b for b in test(book, replay(book, book.draft.model_copy(update={rule: choice}))) if b["cause"] in causes]
            out[rule][choice] = {"left": len(left), "amount": sum(abs(b["amount"]) for b in left)}
    return out


def unmapped(book: Book) -> list[dict]:
    out = {}
    for c in book.cards:
        if c.merchant not in book.draft.merchants:
            m = out.setdefault(c.merchant, {"merchant": c.merchant, "kind": c.kind, "amount": 0, "largest": 0, "charges": 0})
            m["amount"] += c.amount
            m["largest"] = max(m["largest"], c.amount)
            m["charges"] += 1
    return sorted(out.values(), key=lambda m: -m["amount"])
