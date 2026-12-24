"""Decides which tables have to move, in which order, and whether the old warehouse is off before its license renews."""
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import cached_property

from .files import Estate, Job
from .sql import CONSTRUCTS

DAYS = {"table": 0.5, "terabyte": 1.0, "job": 1.0, "view": 0.25, "reader": 2.0}
FULL_YEAR = 12
MOST_ENGINEERS = 12
EXACT_UP_TO = 12  # readers: every order is compared up to here, above it the next best step is taken
KEPT = "Kept for their owners"


@dataclass(frozen=True)
class Terms:
    start: date
    renewal: date
    engineers: int
    day_rate: float
    license: float
    new_monthly: float
    compare_weeks: int
    testing: float
    months: int = 0
    stopped: tuple[str, ...] = ()
    owners: dict[str, str] = field(default_factory=dict)


@dataclass
class Fate:
    move: bool
    readers: list[str]
    path: list[str]
    ask: list[str] = field(default_factory=list)
    state: str = "moves"  # moves, agreed, waiting, or follows: it only fills a table whose owner is asked
    follows: list[str] = field(default_factory=list)  # every such table, because each of their owners has a say
    stopped: list[str] = field(default_factory=list)  # readers that need it in the whole log and are to stop


@dataclass
class Wave:
    reader: str
    start: float
    days: float
    first: date
    last: date
    tables: list[str]
    jobs: list[str]
    both: int


@dataclass
class Total:
    tables: int
    size_gb: float
    jobs: int
    readers: int
    days: float
    built: date
    off: date
    in_time: bool
    work_cost: float
    new_cost: float
    cost: float


def job_days(job: Job) -> float:
    return DAYS["view" if job.view else "job"] + sum(CONSTRUCTS[c] for c in job.sql.constructs)


def table_days(size_gb: float) -> float:
    return DAYS["table"] + DAYS["terabyte"] * size_gb / 1000


def workday(start: date, n: int) -> date:
    """The n-th working day, where the first is `start` or the Monday after it. Public holidays are not known here."""
    if start.weekday() > 4:
        start += timedelta(days=7 - start.weekday())
    weeks, rest = divmod(start.weekday() + n - 1, 5)
    return start - timedelta(days=start.weekday()) + timedelta(days=7 * weeks + rest)


def day_number(length: float) -> int:
    return max(1, math.ceil(round(length, 6)))


class Graph:
    """What has to exist for a table to be filled the way it is today."""

    def __init__(self, estate: Estate):
        self.e = estate
        self.makers: dict[str, list[str]] = defaultdict(list)
        for j in estate.jobs.values():
            for t in j.sql.writes:
                self.makers[t].append(j.name)
        self.procs = {j.name.lower().rsplit(".", 1)[-1]: j.name for j in estate.jobs.values() if not j.view}

    def closure(self, tables, calls=()) -> dict[str, str]:
        """Every table and job needed, each with the one that asked for it first. Jobs are written 'job:name'."""
        asked = {t: "" for t in sorted(tables)} | {f"job:{self.procs[c]}": "" for c in sorted(calls) if c in self.procs}
        queue = list(asked)
        while queue:
            at = queue.pop(0)
            if at.startswith("job:"):
                s = self.e.jobs[at[4:]].sql
                # A job moves whole, so what it writes besides comes along.
                more = [*sorted(s.reads | s.writes), *(f"job:{self.procs[c]}" for c in sorted(s.calls) if c in self.procs)]
            else:
                more = [f"job:{m}" for m in self.makers.get(at, [])]
            for m in more:
                if m not in asked:
                    asked[m] = at
                    queue.append(m)
        return asked


def path_to(asked: dict[str, str], item: str) -> list[str]:
    out = [item]
    while asked[out[-1]]:
        out.append(asked[out[-1]])
    return out[::-1]


class Plan:
    def __init__(self, estate: Estate, terms: Terms, graph: Graph | None = None):
        self.e, self.t = estate, terms
        self.graph = graph or Graph(estate)
        self.window = self._window()
        self.entries = [x for x in estate.log if x.kind == "reader" and x.month in self.window and x.who not in terms.stopped]
        self.readers = sorted({x.who for x in self.entries})
        self.needs = {r: self.graph.closure({t for x in self._of(r) for t in x.sql.reads | x.sql.writes},
                                            {c for x in self._of(r) for c in x.sql.calls}) for r in self.readers}
        kept = {t for t, answer in terms.owners.items() if answer == "keep" and t in estate.tables}
        kept -= {n for need in self.needs.values() for n in need}
        if kept:
            self.needs[KEPT] = self.graph.closure(kept)
        self.items = {n for need in self.needs.values() for n in need}
        self.jobs_moving = {n[4:] for n in self.items if n.startswith("job:")}
        self.blind = {r: n for r in self.readers if (n := len({x.text for x in self._of(r) if x.sql.blind}))}
        self.blind_jobs = sorted(j for j in self.jobs_moving if estate.jobs[j].sql.blind)
        self.fate = self._fates()

    def _of(self, reader: str):
        return [x for x in self.entries if x.who == reader]

    def _window(self) -> list[str]:
        """Months counted back from the newest one in the log, whether or not anything ran in them."""
        first, last = self.e.months[0], self.e.months[-1]
        at = int(last[:4]) * 12 + int(last[5:]) - 1
        full = at - (int(first[:4]) * 12 + int(first[5:]) - 1) + 1
        n = min(self.t.months, full) if self.t.months else full
        return [f"{m // 12}-{m % 12 + 1:02}" for m in range(at - n + 1, at + 1)]

    @property
    def log_short(self) -> bool:
        return len(self.window) < FULL_YEAR

    @property
    def empty_months(self) -> list[str]:
        return [m for m in self.window if m not in set(self.e.months)]

    def _fates(self) -> dict[str, Fate]:
        leaving = [t for t in sorted(self.e.tables) if t not in self.items]
        up = {t: {n for n in self.graph.closure([t]) if n in self.e.tables and n != t} for t in leaving}
        # Only the last table of a chain needs an answer. In a circle the first by name stands for the others.
        ends = [t for t in leaving if not any(t in up[u] and (u not in up[t] or u < t) for u in leaving if u != t)]
        stopping = {}
        for r in sorted(set(self.t.stopped)):
            mine = [x.sql for x in self.e.log if x.kind == "reader" and x.who == r]
            stopping[r] = self.graph.closure({t for s in mine for t in s.reads | s.writes}, {c for s in mine for c in s.calls})
        out = {}
        for t in sorted(self.e.tables):
            if t in self.items:
                by = [r for r, need in self.needs.items() if t in need]
                out[t] = Fate(True, by, min((path_to(self.needs[r], t) for r in by), key=len))
                continue
            f = out[t] = Fate(False, [], [], ask=[*self.blind, *self.blind_jobs], stopped=[r for r, need in stopping.items() if t in need])
            if t in ends:
                f.state = "agreed" if self.t.owners.get(t) == "agreed" else "waiting"
            else:
                f.follows = [u for u in ends if t in up[u]]
                f.state = "follows"
        return out

    @property
    def waiting(self) -> list[str]:
        return [t for t, f in self.fate.items() if f.state == "waiting"]

    @cached_property
    def lost(self) -> dict[str, list[str]]:
        """Tables this window of the log would leave behind although the whole log shows a reader for them."""
        if not self.t.months:
            return {}
        whole = Plan(self.e, replace(self.t, months=0), self.graph)
        return {t: f.readers for t, f in whole.fate.items() if f.move and not self.fate[t].move}

    # Work

    def item_days(self, item: str) -> float:
        d = job_days(self.e.jobs[item[4:]]) if item.startswith("job:") else (
            table_days(self.e.tables[item].size_gb) if item in self.e.tables else 0)
        return d * (1 + self.t.testing / 100)

    def reader_days(self, reader: str) -> float:
        return 0 if reader == KEPT else DAYS["reader"] * (1 + self.t.testing / 100)

    @cached_property
    def days(self) -> float:
        return sum(map(self.item_days, self.items)) + sum(map(self.reader_days, self.needs))

    def _total(self, items, readers: int, days: float) -> Total:
        t = self.t
        built, off = self._dates(days, t.engineers)
        tables = [i for i in items if i in self.e.tables]
        work, new = days * t.day_rate, t.new_monthly * (off - workday(t.start, 1)).days / 30.4375
        in_time = off < t.renewal
        return Total(len(tables), sum(self.e.tables[i].size_gb for i in tables), sum(i.startswith("job:") for i in items), readers, days,
                     built, off, in_time, work, new, work + new + (0 if in_time else t.license))

    def _dates(self, days: float, engineers: int) -> tuple[date, date]:
        built = workday(self.t.start, day_number(days / engineers))
        return built, built + timedelta(weeks=self.t.compare_weeks)

    @cached_property
    def total(self) -> Total:
        return self._total(self.items, len([r for r in self.needs if r != KEPT]), self.days)

    @cached_property
    def everything(self) -> Total:
        items = [*self.e.tables, *(f"job:{j}" for j in self.e.jobs)]
        readers = {x.who for x in self.e.log if x.kind == "reader"}
        return self._total(items, len(readers), sum(map(self.item_days, items)) + sum(map(self.reader_days, readers)))

    @property
    def off(self) -> date:
        return self.total.off

    @property
    def in_time(self) -> bool:
        return self.total.in_time

    @property
    def cost(self) -> float:
        return self.total.cost

    @cached_property
    def engineers_needed(self) -> int | None:
        return next((n for n in range(1, MOST_ENGINEERS + 1) if self._dates(self.days, n)[1] < self.t.renewal), None)

    # Order

    @cached_property
    def waves(self) -> list[Wave]:
        out, done, at = [], set(), 0.0
        for r in self._order():
            new = set(self.needs[r]) - done
            days = (sum(map(self.item_days, new)) + self.reader_days(r)) / self.t.engineers
            later = {n for x in self.needs if x not in [w.reader for w in out] for n in self.needs[x]}
            both = len(done & later & set(self.e.tables))
            out.append(Wave(r, at, days, workday(self.t.start, math.floor(round(at, 6)) + 1), workday(self.t.start, day_number(at + days)),
                            sorted(new & set(self.e.tables)), sorted(n[4:] for n in new if n.startswith("job:")), both))
            done |= new
            at += days
        return out

    @property
    def both_sides(self) -> float:
        """Table-weeks in which a table has to be filled in the old and in the new warehouse."""
        return sum(w.both * w.days for w in self.waves) / 5

    def _order(self) -> list[str]:
        names = list(self.needs)
        n = len(names)
        work, tables = defaultdict(float), defaultdict(int)
        for i, r in enumerate(names):
            work[1 << i] += self.reader_days(r)
        for item in self.items:
            mask = sum(1 << i for i, r in enumerate(names) if item in self.needs[r])
            work[mask] += self.item_days(item)
            tables[mask] += item in self.e.tables
        full = (1 << n) - 1

        def days(done: int) -> float:
            return sum(d for m, d in work.items() if m & done)

        def both(done: int) -> int:
            return sum(c for m, c in tables.items() if m & done and m & full & ~done)

        if n > EXACT_UP_TO:
            order, done = [], 0
            while done != full:
                i = min((i for i in range(n) if not done >> i & 1),
                        key=lambda i: (round(both(done | 1 << i) * days(1 << i), 6), days(done | 1 << i), names[i]))
                order.append(names[i])
                done |= 1 << i
            return order
        length = [days(s) for s in range(full + 1)]
        shared = [both(s) for s in range(full + 1)]
        # Best way to have moved a set of readers: fewest table-days on both sides, then the readers off soonest.
        best: list[tuple[float, float, int]] = [(0.0, 0.0, -1)] + [(math.inf, math.inf, -1)] * full
        for s in range(full):
            for i in range(n):
                if s >> i & 1:
                    continue
                to = s | 1 << i
                score = (round(best[s][0] + (length[to] - length[s]) * shared[s], 6), round(best[s][1] + length[to], 6), i)
                best[to] = min(best[to], score)
        order, s = [], full
        while s:
            i = best[s][2]
            order.append(names[i])
            s ^= 1 << i
        return order[::-1]


def build(estate: Estate, terms: Terms) -> Plan:
    return Plan(estate, terms)
