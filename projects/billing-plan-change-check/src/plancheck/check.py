"""Compares two versions of a billing plan over the book, and finds which setting is behind each broken rule."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from .book import Account
from .engine import Outcome, run, usd
from .plan import SETTINGS, InputError, Plan, changes, show

MAX_CHANGES = 6


@dataclass(frozen=True)
class HouseRules:
    pay_days: int = 15
    notice_days: int = 10
    jump: float = 2.0


RULES = {
    "cancelled": "Policy of a customer who pays every invoice in full is cancelled",
    "sent": "A sent invoice is changed",
    "false_notice": "Cancellation notice to a customer who pays every invoice in full",
    "short_notice": "Cancellation notice too short",
    "pay_days": "Too little time to pay",
    "jump": "Invoice jumps",
    "after_term": "Invoice due after the term ends",
}


def day(d) -> str:
    return f"{d:%b} {d.day}, {d.year}"


@dataclass(frozen=True)
class Fault:
    """One sentence with the case to look at, and how bad it is: days, cents, notices or times, depending on the rule."""

    text: str
    size: float


def broken(account: Account, got: Outcome, rules: HouseRules) -> dict[str, Fault]:
    """Rule -> its worst case. Empty when the policy is billed as the house wants it."""
    found: dict[str, Fault] = {}

    def note(rule: str, size: float, text: str) -> None:
        if rule not in found or size > found[rule].size:
            found[rule] = Fault(text, size)

    sent = sorted((i for i in got.installments if i.sent), key=lambda i: i.number)
    full = account.habit.pays_in_full
    if got.cancelled and full:
        note(
            "cancelled",
            (account.expires - got.cancelled).days,
            f"The policy ends on {day(got.cancelled)} for non-payment, though the customer pays what each invoice asks.",
        )
    if full and (noticed := [i for i in sent if i.notice]):
        i = noticed[0]
        paid = f"paid {usd(i.paid)} on {day(i.paid_on)}" if i.paid_on else "has not paid when the policy ends"
        more = f" {len(noticed)} such notices in the term." if len(noticed) > 1 else ""
        note("false_notice", len(noticed), f"Invoice {i.number}: notice on {day(i.notice)}. The customer {paid}.{more}")
    before = None
    for i in sent:
        name = f"Invoice {i.number}"
        if i.changed_after_sent:
            note(
                "sent",
                abs(i.changed_after_sent),
                f"{name} went out for {usd(i.billed)}. Later it asked for {usd(i.billed + i.changed_after_sent)}.",
            )
        if i.notice and (days := (i.cancels - i.notice).days) < rules.notice_days:
            note(
                "short_notice",
                rules.notice_days - days,
                f"{name}: {days} days from notice to cancellation. The house rule is {rules.notice_days}.",
            )
        if i.number and (days := (i.due - i.sent).days) < rules.pay_days:
            note(
                "pay_days",
                rules.pay_days - days,
                f"{name}: {days} days between sending and due date. The house rule is {rules.pay_days}.",
            )
        if i.number and before and i.billed > before.billed * rules.jump:
            times = i.billed / before.billed
            note("jump", times, f"{name} is {usd(i.billed)} after {usd(before.billed)}, {times:.2f} times as much.")
        if i.due > account.expires:
            note(
                "after_term",
                (i.due - account.expires).days,
                f"{name} is due {day(i.due)}. The policy ends {day(account.expires)}.",
            )
        before = i if i.number and i.billed else before
    return found


# Moving a few cents between invoices does not make an old fault worse: 0.05 times, or one dollar.
SLACK = {"jump": 0.05, "sent": 100}


def harm(now: dict[str, Fault], new: dict[str, Fault]) -> list[str]:
    """The rules that are broken now and were not before, or are broken worse than before."""
    worse = [r for r, f in new.items() if r not in now or f.size > now[r].size + SLACK.get(r, 0)]
    # A policy that is cancelled today has few notices only because it ends early. More of them later is not worse.
    return [r for r in worse if not (r == "false_notice" and r in now and "cancelled" in now)]


def difference(now: Outcome, new: Outcome) -> str:
    """same, cents (every date equal, no invoice more than a dollar apart) or changed"""
    a, b = [[i for i in o.installments if i.sent] for o in (now, new)]
    if [_face(i) for i in a] == [_face(i) for i in b]:
        return "same"
    dates = [[(i.number, i.sent, i.due, i.notice) for i in side] for side in (a, b)]
    if dates[0] == dates[1] and all(abs(x.billed - y.billed) <= 100 for x, y in zip(a, b, strict=True)):
        return "cents"
    return "changed"


def _face(i) -> dict:
    return {
        "sent": i.sent,
        "due": i.due,
        "billed": i.billed,
        "asks": i.billed + i.changed_after_sent,
        "paid": i.paid,
        "paid_on": i.paid_on,
        "notice": i.notice,
    }


def review(current: Plan, proposed: Plan, book: list[Account], rules: HouseRules) -> dict:
    paths = changes(current, proposed)
    if len(paths) > MAX_CHANGES:
        raise InputError(
            f"The new plan changes {len(paths)} settings at once. This check takes up to {MAX_CHANGES}, so that it can try every combination. Split the release."
        )
    # Every combination of the changes is run over the whole book. That is what makes the blame and the advice facts and not guesses.
    combos = [frozenset(c) for n in range(len(paths) + 1) for c in combinations(paths, n)]
    none, full = frozenset(), frozenset(paths)
    outcomes: dict[frozenset, list[Outcome]] = {}
    faults: dict[frozenset, list[dict[str, Fault]]] = {}
    for c in combos:
        plan = current | {p: proposed[p] for p in c}
        got = [run(a, plan) for a in book]
        faults[c] = [broken(a, o, rules) for a, o in zip(book, got, strict=True)]
        # The invoices of all 64 combinations do not fit into the memory of a small server, and only these are shown.
        if len(c) <= 1 or c == full:
            outcomes[c] = got

    accounts = []
    for n, account in enumerate(book):
        now, new = faults[none][n], faults[full][n]
        accounts.append(
            {
                "account": account.number,
                "premium": account.premium,
                "pays": account.habit_text,
                "result": difference(outcomes[none][n], outcomes[full][n]),
                "breaks": [
                    {
                        "rule": r,
                        "text": new[r].text,
                        "today": now[r].text if r in now else None,
                        "because": _smallest(combos, faults, n, r, paths),
                    }
                    for r in harm(now, new)
                ],
                "repairs": [{"rule": r, "text": f.text} for r, f in now.items() if r not in new],
                "already": [{"rule": r, "text": f.text} for r, f in new.items() if r in now and r not in harm(now, new)],
                "cancelled": {"now": outcomes[none][n].cancelled, "new": outcomes[full][n].cancelled},
            }
        )

    def new_faults(c):
        return sum(len(harm(faults[none][n], faults[c][n])) for n in range(len(book)))

    def repairs(c):
        return sum(len(faults[none][n].keys() - faults[c][n].keys()) for n in range(len(book)))

    keep = max((c for c in combos if new_faults(c) == 0), key=lambda c: (repairs(c), len(c)))
    breaking = [a for a in accounts if a["breaks"]]

    def nearest(p: str) -> str | None:
        """The value closest to the new one that breaks nothing next to the changes that are kept."""
        if SETTINGS[p][0] != "int" or p in keep:
            return None
        base = current | {q: proposed[q] for q in keep}
        step = 1 if current[p] > proposed[p] else -1
        for value in range(proposed[p] + step, current[p], step):
            if not any(harm(faults[none][n], broken(a, run(a, base | {p: value}), rules)) for n, a in enumerate(book)):
                return str(value)
        return None

    rows = []
    for p in paths:
        alone = frozenset([p])
        rows.append(
            {
                "path": p,
                "name": SETTINGS[p][3],
                "now": show(p, current[p]),
                "new": show(p, proposed[p]),
                "touches": sum(difference(a, b) != "same" for a, b in zip(outcomes[none], outcomes[alone], strict=True)),
                "repairs": sum(bool(faults[none][n].keys() - faults[alone][n].keys()) for n in range(len(book))),
                "breaks": sum(any(b["because"] == [p] for b in a["breaks"]) for a in breaking),
                "breaks_with": sorted(
                    {q for a in breaking for b in a["breaks"] if p in b["because"] for q in b["because"]} - {p}
                ),
                "breaks_together": sum(any(p in b["because"] and len(b["because"]) > 1 for b in a["breaks"]) for a in breaking),
                "keep": p in keep,
                "nearest": nearest(p),
            }
        )
    return {
        "may_go": not breaking,
        "changes": rows,
        "take_out": [p for p in paths if p not in keep],
        "safe": {"repairs": sum(bool(faults[none][n].keys() - faults[keep][n].keys()) for n in range(len(book)))},
        "combinations": len(combos),
        "accounts": accounts,
        "counts": {
            "policies": len(book),
            "breaks": len(breaking),
            "worse": sum(any(b["today"] for b in a["breaks"]) for a in breaking),
            "repairs": sum(bool(a["repairs"]) for a in accounts),
            "already": sum(bool(a["already"]) for a in accounts),
            **{k: sum(a["result"] == k for a in accounts) for k in ("same", "cents", "changed")},
        },
    }


def _smallest(combos, faults, n: int, rule: str, paths: list[str]) -> list[str]:
    """The fewest changes that break this rule for this policy, or break it worse than today. The combinations are in order of size."""
    return sorted(next(c for c in combos if rule in harm(faults[frozenset()][n], faults[c][n])), key=paths.index)


def compare(account: Account, current: Plan, proposed: Plan) -> dict:
    """The invoices of one policy side by side."""
    now, new = run(account, current), run(account, proposed)
    sides = [{i.number: _face(i) for i in o.installments if i.sent} for o in (now, new)]
    invoices = []
    for number in sorted(sides[0].keys() | sides[1].keys()):
        a, b = sides[0].get(number), sides[1].get(number)
        differs = [k for k in (a or b) if a is None or b is None or a[k] != b[k]]
        invoices.append({"number": number, "now": a, "new": b, "differs": differs})
    return {
        "account": account.number,
        "premium": account.premium,
        "effective": account.effective,
        "expires": account.expires,
        "pays": account.habit_text,
        "endorsements": [{"day": d, "amount": a} for d, a in account.endorsements],
        "invoices": invoices,
        **{
            k: {
                "story": [{"day": d, "text": t} for d, t in o.story],
                "cancelled": o.cancelled,
                "owed": o.owed,
                "refunded": o.refunded,
                "billed": sum(i.billed for i in o.installments if i.sent),
            }
            for k, o in (("now", now), ("new", new))
        },
    }
