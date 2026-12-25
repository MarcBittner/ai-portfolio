"""Plays a cutover plan against both services with the same claims and lookups, minute by minute."""
import zlib
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property

from .stores import Event, New, Old, Truth, family, left

DAY = 1440
DAYS = 28
STEP = 360  # each step of the plan happens at 06:00
RESTART = 360  # minutes until a dead copy job is started again
NEW_CAUSES = ("gap", "opening", "double", "stale", "unfinished")
OLD_CAUSES = ("stopped", "resent", "year", "limit")


def at(day: int) -> int:
    return (day - 1) * DAY + STEP


@dataclass(frozen=True)
class Plan:
    dual: int  # day: claims are written to both
    copy: int  # day: the copy of the history starts
    source: str  # claims or balances
    rate: int  # rows an hour the old database can spare
    dies: bool  # the copy job is killed at 60% and started again from the top
    first: int  # day: the first families are answered by the new service
    share: int  # percent of families in that first group
    all: int  # day: everyone is
    stop: int | None  # day: the old service gets no more claims
    back: int | None  # day: everything is answered by the old service again
    key: str  # none, number or version
    batch: int = 100


@dataclass
class World:
    history: list[Event]
    live: list[Event]

    @cached_property
    def start(self) -> tuple[Old, Truth]:
        old, truth = Old(), Truth()
        for e in self.history:
            old.apply(e)
            truth.apply(e)
        return old, truth

    @cached_property
    def members(self) -> list[str]:
        return sorted({e.member for e in [*self.history, *self.live]})

    @cached_property
    def families(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for m in self.members:
            out.setdefault(family(m), []).append(m)
        return out

    @cached_property
    def kinds(self) -> list[tuple[int, str]]:
        """When each kind of message arrives. These are what a comparison has to see before it means anything."""
        seen = {(e.claim, e.version) for e in self.history}
        out = []
        for e in self.live:
            if e.kind == "lookup":
                continue
            if (e.claim, e.version) in seen:
                kind = "resent"
            elif e.version > 1:
                kind = "correction" if e.ded or e.oop else "reversal"
            else:
                kind = e.kind
            seen.add((e.claim, e.version))
            out.append((e.t, kind))
        return out


@dataclass
class Wrong:
    t: int
    member: str
    by: str
    cause: str
    said: tuple[int, int]
    right: tuple[int, int]


@dataclass
class Change:
    member: str
    old: tuple[int, int]
    new: tuple[int, int]
    right: tuple[int, int]


@dataclass
class Result:
    answers: Counter = field(default_factory=Counter)
    causes: Counter = field(default_factory=Counter)
    wrong: list[Wrong] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)  # members whose answer moves on the day everyone switches
    differ: dict[int, tuple[int, int, int]] = field(default_factory=dict)  # day: members that differ, old wrong, new wrong
    ready: int | None = None  # when the copy was complete
    copied: int = 0
    lookups: Counter = field(default_factory=Counter)  # by day


def in_first_group(fam: str, share: int) -> bool:
    return zlib.crc32(b"group " + fam.encode()) % 100 < share


class Copy:
    """The copy job. It takes its list of rows when it starts and writes them in batches at the given rate."""

    def __init__(self, plan: Plan, world: World, old: Old, new: New):
        self.plan, self.old, self.new = plan, old, new
        self.start = at(plan.copy)
        if plan.source == "claims":
            rows = {(e.claim, e.version): e for e in [*world.history, *world.live] if e.kind != "lookup" and e.t < self.start}
            self.rows: list = list(rows.values())
        else:
            self.rows = sorted({family(m) for m in world.members})
        self.done, self.t0 = 0, self.start
        self.dies_at = int(len(self.rows) * .6) if plan.dies else None
        self.finished: int | None = None

    def advance(self, t: int) -> None:
        while self.finished is None and t >= self.t0:
            size = min(self.plan.batch, len(self.rows) - self.done)
            ends = self.t0 + -(-(self.done + size) * 60 // self.plan.rate)
            if self.dies_at is not None and self.done + size > self.dies_at:
                killed = self.t0 + -(-self.dies_at * 60 // self.plan.rate)
                if t < killed:
                    return
                self.write(self.rows[self.done:self.done + size], self.dies_at - self.done)
                self.done, self.t0, self.dies_at = 0, killed + RESTART, None
                continue
            if t < ends:
                return
            self.write(self.rows[self.done:self.done + size], None)
            self.done += size
            if self.done >= len(self.rows):
                self.finished = ends

    def write(self, rows: list, fail_after: int | None) -> None:
        if self.plan.source == "claims":
            try:
                self.new.batch(rows, fail_after)
            except RuntimeError:
                pass  # the transaction is gone, the batches before it stay
        elif fail_after is None:
            for fam in rows:
                self.new.open_with(fam, self.old.sums(fam))


def why_new(fam: str, new: New, truth: Truth, plan: Plan, copy: Copy) -> str:
    rows = new.rows(fam)
    have: dict[str, int] = {}
    for claim, version, _, _, _ in rows:
        have[claim] = max(version, have.get(claim, 0))
    count = Counter(r[0] for r in rows)
    claims = truth.claims.get(fam, {})
    lost = [e for e in claims.values() if have.get(e.claim, 0) < e.version and at(plan.copy) <= e.t < at(plan.dual)]
    if lost:
        return "gap"
    if any(r[0].startswith("OPENING ") for r in rows):
        return "opening"
    if plan.key == "none" and any(n > claims[c].version for c, n in count.items() if c in claims):
        return "double"
    if any(c in claims and v < claims[c].version for c, v in have.items()):
        return "stale" if copy.finished is not None or plan.key == "number" else "unfinished"
    return "unfinished"


def mismatches(fam: str, new: New, truth: Truth) -> list[tuple[Event, tuple[int, int] | None]]:
    """The family's claims that the ledger holds with another amount, or not at all (None)."""
    held: dict[str, tuple[int, int]] = {}
    for claim, _, _, d, o in new.rows(fam):  # versions come in rising order
        a, b = held.get(claim, (0, 0)) if new.key == "none" else (0, 0)
        held[claim] = a + d, b + o
    return [(e, held.get(e.claim)) for e in sorted(truth.claims.get(fam, {}).values()) if held.get(e.claim, (0, 0)) != (e.ded, e.oop)]


def why_old(fam: str, old: Old) -> str:
    return next((f for f in OLD_CAUSES if f in old.faults.get(fam, ())), "limit")


def play(plan: Plan, world: World, watch=None, daily: bool = True) -> tuple[Result, Old, New, Truth]:
    """`watch(event, old, new, truth)` is called after each message. `daily`: compare all members each morning."""
    old, truth = (s.fork() for s in world.start)
    new, r = New(plan.key), Result()
    copy = Copy(plan, world, old, new)
    dual, first, everyone = at(plan.dual), at(plan.first), at(plan.all)
    stop = at(plan.stop) if plan.stop else None
    back = at(plan.back) if plan.back else None
    marks = [at(d) for d in range(1, DAYS + 1)] if daily else []
    todo = iter(marks)
    mark = next(todo, None)

    def compare(t: int) -> None:
        copy.advance(t)
        day = t // DAY + 1
        if t != everyone and (copy.finished is None or t < dual):
            return
        differ = old_wrong = new_wrong = 0
        for fam, people in world.families.items():
            mine, theirs = old.sums(fam), new.sums(fam)
            if mine == theirs:
                continue
            real = truth.sums(fam)
            for m in people:
                a, b, c = left(m, mine), left(m, theirs), left(m, real)
                if a == b:
                    continue
                differ, old_wrong, new_wrong = differ + 1, old_wrong + (a != c), new_wrong + (b != c)
                if t == everyone:
                    r.changes.append(Change(m, a, b, c))
        r.differ[day] = differ, old_wrong, new_wrong

    for e in world.live:
        while mark is not None and mark <= e.t:
            compare(mark)
            mark = next(todo, None)
        copy.advance(e.t)
        if e.kind != "lookup":
            truth.apply(e)
            if stop is None or e.t < stop:
                old.apply(e)
            else:
                old.missed(e)
            if e.t >= dual:
                new.apply(e)
        else:
            fam = family(e.member)
            by_new = (e.t >= everyone or e.t >= first and in_first_group(fam, plan.share)) and not (back is not None and e.t >= back)
            said, right = (new if by_new else old).left(e.member), truth.left(e.member)
            r.answers["new" if by_new else "old"] += 1
            r.lookups[e.t // DAY + 1] += 1
            if said != right:
                cause = why_new(fam, new, truth, plan, copy) if by_new else why_old(fam, old)
                r.causes[cause] += 1
                r.wrong.append(Wrong(e.t, e.member, "new" if by_new else "old", cause, said, right))
        if watch:
            watch(e, old, new, truth)
    while mark is not None:
        compare(mark)
        mark = next(todo, None)
    copy.advance(DAYS * DAY)
    r.ready = max(copy.finished, dual) if copy.finished is not None else None
    r.copied = len(copy.rows)
    return r, old, new, truth


def run(plan: Plan, world: World, daily: bool = True) -> Result:
    return play(plan, world, daily=daily)[0]
