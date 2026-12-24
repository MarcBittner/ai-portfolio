"""What the log says would break if one module's tables moved to their own service."""
from collections import Counter
from dataclasses import dataclass, field

from .drill import DESIGNS, passes
from .log import ParsedLog, Statement, Transaction
from .plan import Plan


@dataclass
class Line:
    sql: str
    moves: bool


@dataclass
class Work:
    kind: str
    weeks: float
    seen: int
    entry: str = ""
    caller: str = ""
    caller_moves: bool = False
    tables: list[str] = field(default_factory=list)
    local: list[str] = field(default_factory=list)
    remote: list[str] = field(default_factory=list)
    decision: bool = False
    repeatable: bool = False
    design: str = ""
    best_design: str = ""
    safe: bool = True
    per_request: int = 0
    columns: dict[str, list[str]] = field(default_factory=dict)
    lines: list[Line] = field(default_factory=list)

    @property
    def shape(self) -> tuple[int, int, bool, bool]:
        return len(self.local), len(self.remote), self.decision, self.repeatable


@dataclass
class Gap:
    kind: str
    name: str


@dataclass
class Boundary:
    module: str
    work: list[Work]
    gaps: list[Gap]
    weeks: float
    inside: set[str]


@dataclass
class Shared:
    caller: str
    caller_moves: bool
    local: dict[str, None] = field(default_factory=dict)
    remote: dict[str, None] = field(default_factory=dict)
    locked: dict[str, None] = field(default_factory=dict)
    columns: dict[str, list[str]] = field(default_factory=dict)
    repeatable: bool = True
    seen: int = 0
    example: Transaction | None = None


def merge(into: dict[str, list[str]], more: dict[str, list[str]]) -> None:
    for table, columns in more.items():
        have = into.setdefault(table, [])
        have.extend(c for c in columns if c not in have)


class Finder:
    def __init__(self, module: str, plan: Plan):
        self.module, self.plan, self.owner = module, plan, plan.owner_of()
        self.shared: dict[tuple[str, bool], Shared] = {}
        self.commands: dict[tuple[str, bool], Shared] = {}
        self.joins: dict[tuple[str, tuple[str, ...]], Work] = {}
        self.reads: dict[tuple[bool, str], Work] = {}
        self.per_run: Counter = Counter()
        self.run_entry: dict[int, str] = {}
        self.gaps: dict[tuple[str, str], None] = {}

    def inside(self, table: str) -> bool:
        return self.owner.get(table) == self.module

    def lines(self, tx: Transaction) -> list[Line]:
        return [Line(s.sql.text[:600], any(self.inside(t) for t in s.sql.tables)) for s in tx.statements[:40]]

    def find_gaps(self, tx: Transaction) -> None:
        ours = any(s.pack == self.module or any(self.inside(t) for t in s.sql.tables) for s in tx.statements)
        for s in tx.statements:
            if not s.pack:
                self.gaps[("untagged", s.entry or "no tag at all")] = None
            if s.sql.opaque and (ours or not s.pack):
                self.gaps[("procedure", s.entry or s.sql.text[:60])] = None
            if ours:
                for t in s.sql.tables:
                    if t not in self.owner:
                        self.gaps[("table_without_owner", t)] = None

    def add(self, tx: Transaction) -> None:
        self.find_gaps(tx)
        if not tx.pack:
            return
        caller = tx.pack == self.module
        local, remote, locked = {}, {}, {}
        for s in tx.statements:
            for t in s.sql.writes:
                if t in self.owner:
                    (local if self.inside(t) == caller else remote)[t] = None
            for t in s.sql.locks:
                if t in self.owner and self.inside(t) != caller:
                    locked[t] = None
        key = (tx.entry or tx.pack, caller)
        bucket = self.shared if local and (remote or locked) else self.commands if remote else None
        if bucket is not None:
            found = bucket.setdefault(key, Shared(tx.pack, caller))
            found.local |= local
            found.remote |= remote
            found.locked |= locked
            found.seen += 1
            for s in tx.statements:
                merge(found.columns, {t: c for t, c in s.sql.columns.items() if t in remote})
                if any(t in remote for t in s.sql.writes):
                    found.repeatable &= s.sql.repeatable
            if found.example is None or len(tx.statements) > len(found.example.statements):
                found.example = tx
        for s in tx.statements:
            self.statement(tx, s, caller)

    def statement(self, tx: Transaction, s: Statement, caller: bool) -> None:
        known = [t for t in sorted(s.sql.tables) if t in self.owner]
        if len({self.inside(t) for t in known}) == 2:
            work = self.joins.setdefault((tx.entry, tuple(known)), Work(
                "join", self.plan.rates.join, 0, tx.entry, tx.pack, caller, known, lines=self.lines(Transaction([s]))))
            work.seen += 1
            merge(work.columns, s.sql.selected)
            return
        if s.sql.writes or s.sql.locks:
            return
        for t in known:
            there = self.inside(t)
            if there == caller:
                continue
            work = self.reads.setdefault((there, t), Work(
                "read", self.plan.rates.read, 0, tx.entry, tx.pack, caller, [t], lines=self.lines(Transaction([s]))))
            work.seen += 1
            merge(work.columns, s.sql.selected)
            self.per_run[(there, t, s.run)] += 1
            self.run_entry[s.run] = tx.entry

    def result(self, designs: dict[str, str]) -> list[Work]:
        rates, work = self.plan.rates, []
        for (entry, moves), f in self.shared.items():
            w = Work("shared", 0, f.seen, entry, f.caller, moves,
                     [*f.local, *f.remote, *(t for t in f.locked if t not in f.remote)], list(f.local), list(f.remote),
                     bool(f.locked), f.repeatable, columns=f.columns, lines=self.lines(f.example))
            safe = [d for d in DESIGNS if passes(d, *w.shape)]
            w.best_design = min(safe, key=lambda d: getattr(rates, d))
            w.design = designs.get(entry, w.best_design)
            w.safe, w.weeks = w.design in safe, getattr(rates, w.design)
            work.append(w)
        for (entry, moves), f in self.commands.items():
            if (entry, moves) in self.shared:
                continue
            work.append(Work("command", rates.command, f.seen, entry, f.caller, moves, list(f.remote),
                             remote=list(f.remote), columns=f.columns, lines=self.lines(f.example)))
        work += self.joins.values()
        for (there, t, run), n in self.per_run.items():
            read = self.reads[(there, t)]
            if n > read.per_request:
                read.per_request, read.entry = n, self.run_entry[run]
        for read in self.reads.values():
            if read.per_request >= rates.batch_from:
                read.kind, read.weeks = "batch", rates.batch
            work.append(read)
        order = {"shared": 0, "command": 1, "join": 2, "batch": 3, "read": 4}
        return sorted(work, key=lambda w: (order[w.kind], -w.weeks, w.entry, w.tables))


def boundary(module: str, log: ParsedLog, plan: Plan, designs: dict[str, str] | None = None) -> Boundary:
    finder = Finder(module, plan)
    for tx in log.transactions:
        finder.add(tx)
    touched = {t for tx in log.transactions for s in tx.statements for t in s.sql.tables}
    if not any(finder.inside(t) for t in touched):
        finder.gaps[("module_not_seen", module)] = None
    seen = {s.entry for tx in log.transactions for s in tx.statements}
    for job in plan.modules[module].jobs:
        if job not in seen:
            finder.gaps[("job_not_seen", job)] = None
    if not plan.modules[module].owner.strip():
        finder.gaps[("nobody_on_call", module)] = None
    work = finder.result(designs or {})
    weeks = round(plan.rates.move_module + sum(w.weeks for w in work), 2)
    return Boundary(module, work, [Gap(k, n) for k, n in finder.gaps], weeks,
                    {t for t, m in finder.owner.items() if m == module})
