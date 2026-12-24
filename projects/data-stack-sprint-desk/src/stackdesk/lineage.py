"""Who needs each table. A table may stop only when no reader needs it or anything built from it."""
import itertools
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median

from .inputs import Facts

BURST_GAP = 14


@dataclass
class Reader:
    id: str
    name: str
    owner: str
    declared: bool
    state: str  # recent, seasonal or unread
    nodes: list[str]
    promise: float
    promise_written: bool
    users: list[str] = field(default_factory=list)
    last_read: date | None = None
    next_read: date | None = None


def usage(days: list[date], today: date, window: int) -> tuple[str, date | None, date | None]:
    """recent; seasonal when three or more bursts of reading come at an even pace and the next is due; or unread."""
    days = sorted({d for d in days if d <= today})
    if not days:
        return "unread", None, None
    last = days[-1]
    if (today - last).days <= window:
        return "recent", last, None
    bursts = [days[0]] + [b for a, b in itertools.pairwise(days) if (b - a).days > BURST_GAP]
    gaps = [(b - a).days for a, b in itertools.pairwise(bursts)]
    if len(gaps) >= 2:
        pace = median(gaps)
        due = bursts[-1] + timedelta(days=round(pace))
        if max(gaps) <= pace * 1.35 and min(gaps) >= pace * 0.65 and today <= due + timedelta(days=pace / 2):
            return "seasonal", last, due
    return "unread", last, None


class Lineage:
    def __init__(self, facts: Facts, window: int, answers: dict[str, str]):
        self.facts, self.answers = facts, answers
        today = facts.today
        state = {n: usage([d for d, _ in facts.reads.get(n, [])], today, window) for n in facts.nodes}
        fallback = facts.team.unwritten_promise_hours
        self.readers: dict[str, Reader] = {}
        covered = set()
        for e in facts.exposures.values():
            # A dashboard reads all of its tables, so the least used one says whether it is still opened.
            states = [state[p] for p in e.parents] or [("unread", None, None)]
            kind = next(k for k in ("unread", "seasonal", "recent") if any(s[0] == k for s in states))
            lasts = [s[1] for s in states]
            r = Reader(e.id, e.name, e.owner, True, kind, e.parents, e.promise or fallback, e.promise is not None,
                       self.users(e.parents), None if None in lasts else min(lasts),
                       min((s[2] for s in states if s[2]), default=None))
            self.readers[r.id] = r
            if kind != "unread":
                covered |= set(e.parents)
        for n, (kind, last, due) in state.items():
            if kind != "unread" and n not in covered:
                users = self.users([n], window if kind == "recent" else None)
                i = f"reader:{n}"
                self.readers[i] = Reader(i, f"{', '.join(users[:3])} reading {facts.nodes[n].name}",
                                         "nobody written down", False, kind, [n], fallback, False, users, last, due)
        self.needs = {r.id: self.up(r.nodes) for r in self.readers.values() if self.counts(r)}
        self.needed_by: dict[str, set[str]] = {n: set() for n in facts.nodes}
        for r, ns in self.needs.items():
            for n in ns:
                self.needed_by[n].add(r)
        self.blind = self.why_blind(window)
        self.dead = set() if self.blind else {n for n, by in self.needed_by.items() if not by}

    def counts(self, r: Reader) -> bool:
        return not (r.state == "unread" and self.answers.get(r.id) == "drop")

    def why_blind(self, window: int) -> str:
        first, last, today = self.facts.first_read, self.facts.last_read, self.facts.today
        if not first:
            return "reads.csv has no reads, so nothing is called unused."
        if (today - first).days < window:
            return (f"reads.csv goes back {(today - first).days} days, less than the {window} days asked for, "
                    "so nothing is called unused.")
        if (today - last).days > 14:
            return f"reads.csv ends on {last}, long before the query history does, so nothing is called unused."
        return ""

    def users(self, nodes: list[str], within: int | None = None) -> list[str]:
        seen: dict[str, date] = {}
        for n in nodes:
            for d, u in self.facts.reads.get(n, []):
                if within is None or (self.facts.today - d).days <= within:
                    seen[u] = max(d, seen.get(u, d))
        return sorted(seen, key=lambda u: seen[u], reverse=True)

    def walk(self, start, step: str) -> set[str]:
        seen, todo = set(start), list(start)
        while todo:
            for n in getattr(self.facts.nodes[todo.pop()], step):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen

    def up(self, nodes) -> set[str]:
        return self.walk(nodes, "parents")

    def down(self, nodes) -> set[str]:
        return self.walk(nodes, "children")

    def dead_branches(self) -> list[set[str]]:
        """Unneeded tables, grouped with the unneeded tables they feed or are fed by."""
        left, out = set(self.dead), []
        while left:
            group, todo = set(), [min(left)]
            while todo:
                n = todo.pop()
                if n in left:
                    left.remove(n)
                    group.add(n)
                    todo += self.facts.nodes[n].parents + self.facts.nodes[n].children
            out.append(group)
        return out

    def branch(self, reader_id: str) -> set[str]:
        """Everything that could stop if this one reader went away. dbt will not run a model whose parent is disabled,
        so unneeded models that hang off the branch go with it."""
        only = {n for n, by in self.needed_by.items() if by == {reader_id}}
        return self.down(only)

    def broken_by(self, stopped: set[str]) -> list[Reader]:
        return [self.readers[r] for r, ns in self.needs.items() if ns & stopped]
