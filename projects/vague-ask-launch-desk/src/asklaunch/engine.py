"""What a vague ask decides, and which questions still change a result.

A reading of the ask fixes three things: what each vague word means, which sentence wins when two apply, and what
happens when no sentence applies. A request is decided when every reading still open gives the same result.
"""
import itertools
import operator
from copy import deepcopy
from dataclasses import dataclass, field

OUTCOMES = {"approve": "Approve", "manager": "Manager", "account_manager": "Account manager",
            "review": "Review by hand", "refuse": "Refuse"}
OPS = {"<=": operator.le, "<": operator.lt, ">=": operator.ge, ">": operator.gt, "==": operator.eq, "!=": operator.ne}
NEVER = float("inf")  # no earlier credit: longer ago than any number of days


class Contradiction(ValueError):
    """The answer would put a sentence both above and below another."""


@dataclass
class Draft:
    rules: list[dict]  # {id, quote, outcome, when: [condition id]}
    conditions: dict[str, dict]  # id: {word, options: [{key, tests: [[field, op, value]]}]}
    rest: str | None = None
    answers: dict[str, str] = field(default_factory=dict)
    order: set[tuple[str, str]] = field(default_factory=set)  # (wins, loses)

    def copy(self) -> "Draft":
        return deepcopy(self)

    def with_order(self, wins: str, loses: str) -> "Draft":
        order = {p for p in self.order if p != (loses, wins)} | {(wins, loses)}
        if (loses, wins) in closure(order):
            raise Contradiction("This goes against your earlier answers about which sentence wins. Reopen one first.")
        d = self.copy()
        d.order = order
        return d

    def with_answer(self, question: str, key: str) -> "Draft":
        if question.startswith("order:"):
            a, b = question.split(":")[1:]
            return self.with_order(key, b if key == a else a)
        d = self.copy()
        if question == "rest":
            d.rest = key
        else:
            d.answers[question] = key
        return d


def closure(order: set[tuple[str, str]]) -> set[tuple[str, str]]:
    out = set(order)
    while more := {(a, d) for a, b in out for c, d in out if b == c} - out:
        out |= more
    return out


def holds(tests: list, row: dict) -> bool:
    for name, op, value in tests:
        actual = row[name]
        if not OPS[op](NEVER if actual is None else actual, value):
            return False
    return True


class Reading:
    """All readings of a draft that are still open."""

    def __init__(self, draft: Draft):
        self.outcome = {r["id"]: r["outcome"] for r in draft.rules}
        self.when = {r["id"]: r["when"] for r in draft.rules}
        self.above = closure(draft.order)
        self.rest = draft.rest
        self.options = {c: [o["tests"] for o in x["options"] if draft.answers.get(c, o["key"]) == o["key"]]
                        for c, x in draft.conditions.items()}

    def matches(self, row: dict) -> tuple[list[str], list[tuple[dict, list[str]]]]:
        """The conditions whose open answers disagree about this request, and the sentences that apply each way."""
        truth = {c: {holds(t, row) for t in tests} for c, tests in self.options.items()}
        unsure = [c for c, t in truth.items() if len(t) > 1]
        sure = {c: next(iter(t)) for c, t in truth.items() if len(t) == 1}
        ways = []
        for values in itertools.product((True, False), repeat=len(unsure)):
            true = sure | dict(zip(unsure, values))
            ways.append((true, [r for r, when in self.when.items() if all(true[c] for c in when)]))
        return unsure, ways

    def winners(self, hit: list[str]) -> list[str]:
        """Sentences that come first in some order still open."""
        return [r for r in hit if not any((s, r) in self.above for s in hit)]

    def results(self, hit: list[str]) -> set[str]:
        if hit:
            return {self.outcome[r] for r in self.winners(hit)}
        return {self.rest} if self.rest else set(OUTCOMES)

    def possible(self, row: dict) -> set[str]:
        return set().union(*(self.results(hit) for _, hit in self.matches(row)[1]))

    def deciding(self, row: dict) -> list[str]:
        """Sentences that can carry the result; "rest" when none may apply."""
        found = {}
        for _, hit in self.matches(row)[1]:
            found |= dict.fromkeys(self.winners(hit) or ["rest"])
        return list(found)

    def matters(self, row: dict) -> set[str]:
        """Questions whose answer can change this request's result under some reading of the others."""
        unsure, ways = self.matches(row)
        found = set()
        for _, hit in ways:
            if not hit and not self.rest:
                found.add("rest")
            for a, b in itertools.combinations(sorted(self.winners(hit)), 2):
                if self.outcome[a] != self.outcome[b]:
                    found.add(f"order:{a}:{b}")
        hits = {tuple(true[c] for c in unsure): hit for true, hit in ways}
        for i, c in enumerate(unsure):
            if any(self.differ(hit, hits[k[:i] + (False,) + k[i + 1:]]) for k, hit in hits.items() if k[i]):
                found.add(c)
        return found

    def differ(self, one: list[str], two: list[str]) -> bool:
        """Can one and the same order of the sentences give these two sets different results?"""
        if not one or not two:
            return one != two and len(self.results(one) | self.results(two)) > 1
        return any(self.outcome[x] != self.outcome[y] and not (x in two and y in one)
                   for x in self.winners(one) for y in self.winners(two))


def choices(draft: Draft, question: str) -> list[str]:
    if question == "rest":
        return list(OUTCOMES)
    if question.startswith("order:"):
        return question.split(":")[1:]
    return [o["key"] for o in draft.conditions[question]["options"]]


def assess(draft: Draft, rows: list[dict]) -> dict:
    """Which requests are open, and what each possible answer would leave open."""
    reading = Reading(draft)
    possible = [reading.possible(r) for r in rows]
    open_rows = [r for r, p in zip(rows, possible) if len(p) > 1]
    touched: dict[str, list[dict]] = {}
    for r in open_rows:
        for q in reading.matters(r):
            touched.setdefault(q, []).append(r)
    questions = []
    for q, hit in touched.items():
        decided = [r for r in hit if r.get("decided")]
        options = []
        for key in choices(draft, q):
            try:
                after = Reading(draft.with_answer(q, key))
            except Contradiction:
                continue
            # An order can imply another one, so it may also close requests it does not touch itself.
            again = open_rows if q.startswith("order:") else hit
            closed = {r["id"] for r in again if len(after.possible(r)) == 1}
            left = [r["id"] for r in open_rows if r["id"] not in closed]
            fits = [r["id"] for r in decided if r["decided"] in after.possible(r)]
            options.append({"key": key, "left": len(left), "fits": len(fits), "left_rows": left})
        questions.append({"id": q, "rows": [r["id"] for r in hit], "of": len(decided), "options": options,
                          "best": best(options)})
    questions.sort(key=lambda q: (q["best"]["left"], -len(q["rows"]), q["id"]))
    return {"possible": possible, "questions": questions}


def best(options: list[dict]) -> dict:
    """The answer that past decisions fit most often; `told` says whether they separate the answers at all."""
    top = max(o["fits"] for o in options)
    first = next(o for o in options if o["fits"] == top)
    return first | {"told": [o["fits"] for o in options].count(top) == 1}


CLEAR = 0.9  # past decisions settle a question when one answer alone fits at least this share of them


def settled_by_past(draft: Draft, rows: list[dict]) -> tuple[list[tuple[str, str]], dict]:
    """Answers that past decisions already give, one after the other, because each makes the next one clearer.

    Also what is still open once they are taken.
    """
    found = []
    while True:
        now = assess(draft, rows)
        clear = [q for q in now["questions"]
                 if q["best"]["told"] and q["of"] >= 3 and q["best"]["fits"] >= CLEAR * q["of"]]
        if not clear:
            return found, now
        q = clear[0]
        found.append((q["id"], q["best"]["key"]))
        draft = draft.with_answer(*found[-1])


SHARED = ("item", "plan")
MIN_HITS, MIN_SHARE = 3, 0.9


def unwritten(draft: Draft, rows: list[dict]) -> dict:
    """Past decisions that no open reading gives, and the one trait that would explain them."""
    reading = Reading(draft)
    decided = [r for r in rows if r.get("decided")]
    odd = [r for r in decided if r["decided"] not in reading.possible(r)]
    found = None
    for name in SHARED:
        for value, outcome in sorted({(r[name], r["decided"]) for r in odd}):
            same = [r for r in decided if r[name] == value]
            hits = sum(r["decided"] == outcome for r in same)
            explains = sum(r[name] == value and r["decided"] == outcome for r in odd)
            if explains >= MIN_HITS and hits / len(same) >= MIN_SHARE and (not found or explains > found["explains"]):
                found = {"field": name, "value": value, "outcome": outcome, "hits": hits, "of": len(same),
                         "explains": explains}
    return {"rows": [r["id"] for r in odd], "rule": found}
