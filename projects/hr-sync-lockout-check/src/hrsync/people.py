"""Who does an account belong to? Judged from everything both exports say, not only from the sync's own match rule."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .parse import Account, InputError, Row, fold

NUMBER, ADDRESS, FULL_NAME, PART_NAME, JOINED = 3, 3, 2, 1, 1
CERTAIN, CERTAIN_LEAD = 4, 2
NAMESAKES = 20  # more people than this with one name are not told apart by name anyway


@dataclass(eq=False)
class Person:
    rows: list[Row] = field(default_factory=list)

    def current(self, day: date) -> Row:
        return next((r for r in self.rows if r.works(day)), None) or max(self.rows, key=lambda r: (r.start or date.min))

    def works(self, day: date) -> bool:
        return any(r.works(day) for r in self.rows)

    def expected(self, day: date) -> bool:
        return any(r.works(day) or r.starts_later(day) for r in self.rows)


@dataclass
class Owner:
    person: Person | None = None
    grade: str = "none"  # certain, likely, two, none
    others: list[Person] = field(default_factory=list)
    score: int = 0
    same: list[str] = field(default_factory=list)


def group(rows: list[Row], day: date) -> list[Person]:
    """Rows of one person: same number and a shared name, or same address and the same full name (a rehire)."""
    people, by_number, by_mail = [], defaultdict(list), {}
    for r in rows:
        first, last = fold(r.first), fold(r.last)
        p = next((p for p, f, n in by_number[r.number] if (f and f == first)
                  or (n and n == last and (f.startswith(first) or first.startswith(f)))), None)
        p = p or (by_mail.get((r.email, first + last)) if r.email else None)
        if by_number[r.number] and all(p is not q for q, _, _ in by_number[r.number]):
            raise InputError(f"HR export, lines {by_number[r.number][0][0].rows[0].n} and {r.n}: employee number {r.number} "
                             "is on two different people. Correct it in HR first")
        if p is None:
            p = Person()
            people.append(p)
        p.rows.append(r)
        by_number[r.number].append((p, first, last))
        by_mail[(r.email, first + last)] = p
    for p in people:
        active = [r for r in p.rows if r.works(day)]
        if len({r.email for r in active}) > 1:
            raise InputError(f"HR export, lines {active[0].n} and {active[1].n}: {active[0].name} has two active rows with "
                             "different work emails. Correct it in HR first")
    return people


def owners(people: list[Person], accounts: list[Account]) -> dict[str, Owner]:
    number, mail, name, joined = (defaultdict(set) for _ in range(4))
    for p in people:
        for r in p.rows:
            number[r.number].add(p)
            if r.email:
                mail[r.email].add(p)
            name[(fold(r.first), fold(r.last))].add(p)
            if r.start and r.department:
                for part in {fold(r.first), fold(r.last)} - {""}:
                    joined[(part, fold(r.department), r.start)].add(p)
    return {a.email: judge(a, number, mail, name, joined) for a in accounts}


def few(people: set[Person]) -> set[Person]:
    return people if len(people) <= NAMESAKES else set(sorted(people, key=lambda p: p.rows[0].n)[:NAMESAKES])


def judge(a: Account, number, mail, name, joined) -> Owner:
    first, last = fold(a.first), fold(a.last)
    found = set(number.get(a.number, ())) if a.number else set()
    for address in (a.email, *a.aliases):
        found |= mail.get(address, set())
    found |= few(name.get((first, last), set())) if first or last else set()
    if a.created and a.department:
        for part in {first, last} - {""}:
            found |= few(joined.get((part, fold(a.department), a.created), set()))
    ranked = []
    for p in found:
        score, same = 0, []
        if a.number and any(r.number == a.number for r in p.rows):
            score, same = score + NUMBER, [*same, "employee number"]
        if any(r.email and r.email in (a.email, *a.aliases) for r in p.rows):
            score, same = score + ADDRESS, [*same, "email address"]
        if any((fold(r.first), fold(r.last)) == (first, last) for r in p.rows):
            score, same = score + FULL_NAME, [*same, "full name"]
        elif any((first and fold(r.first) == first) or (last and fold(r.last) == last) for r in p.rows):
            score, same = score + PART_NAME, [*same, "part of the name"]
        if a.created and any(r.start == a.created and fold(r.department) == fold(a.department) for r in p.rows):
            score, same = score + JOINED, [*same, "start day and department"]
        ranked.append((score, min(r.n for r in p.rows), p, same))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    if not ranked:
        return Owner()
    score, _, person, same = ranked[0]
    second = ranked[1][0] if len(ranked) > 1 else 0
    if score >= CERTAIN and score - second >= CERTAIN_LEAD:
        return Owner(person, "certain", [], score, same)
    if score > second and score >= FULL_NAME:
        return Owner(person, "likely", [], score, same)
    if score == second:
        return Owner(None, "two", [p for s, _, p, _ in ranked if s == score][:5], score, same)
    return Owner()


