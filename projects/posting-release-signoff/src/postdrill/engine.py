"""Runs a release's own SQL through the crashes, resends and rollbacks of a rollout, on a real SQLite database.

Four places a deposit can be handled, in the order a rollout passes them:
B old version before the migration, M old version after it, N new version, R old version after the rollback.
"""
import sqlite3
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

from .release import Release, Step, bare

OPENING = 100_000
ACCOUNT = "20417"
TENANTS = {"A": "quillhaven", "B": "tarnbrook"}
TENANT_NAMES = {"A": "Quillhaven Credit Union", "B": "Tarnbrook Savings"}
EVENTS = {  # the second institution uses the same deposit number and account number on purpose
    "main": {"tenant_id": "quillhaven", "account_no": ACCOUNT, "event_id": "DEP-7001", "amount_cents": 25_000},
    "same": {"tenant_id": "quillhaven", "account_no": ACCOUNT, "event_id": "DEP-7002", "amount_cents": 25_000},
    "other": {"tenant_id": "tarnbrook", "account_no": ACCOUNT, "event_id": "DEP-7001", "amount_cents": 9_000},
}
PATHS = ("BB", "BM", "BN", "MM", "MN", "NM", "NN", "BR", "MR", "NR", "RR")
# Handled twice during the rollout, then rolled back, then sent once more.
LONG_PATHS = ("BMR", "BNR", "MMR", "MNR", "NMR", "NNR")
MIXES = ("solo", "same", "other_after", "other_before")
FAULTS = ("none", "crash", "dup", "pause")
REQUIREMENTS = {
    "once": "Every deposit is posted once, never twice",
    "lost": "No deposit is lost",
    "balance": "Balances agree with the ledger, on the right account",
    "apart": "One institution's deposits never change another's",
    "told": "Every posted deposit is announced downstream",
    "runs": "Every script and every handler runs without an error",
    "shape": "Other teams can still read the shared tables",
}
PLANS = {"rolling": "Rolling deploy", "drain": "Drain and switch"}
OP_LIMIT = 60_000
SECONDS = 12.0
DENIED_FUNCTIONS = {"load_extension", "random", "randomblob", "zeroblob"}


class DrillError(ValueError):
    """The SQL cannot be drilled at all, as opposed to failing a requirement."""


@dataclass(frozen=True)
class Schedule:
    path: str
    fault: str = "none"
    point: int = 0
    mix: str = "solo"

    @property
    def id(self) -> str:
        return f"{self.path}-{self.fault}-{self.point}-{self.mix}"

    @property
    def way(self) -> str:
        return "back" if self.path[-1] == "R" else "forward"

    @property
    def cell(self) -> str:
        return self.path[0] + self.path[-1]

    def in_plan(self, plan: str) -> bool:
        if plan == "rolling":
            return self.path != "BB"
        # A drained queue holds nothing half done, so only a late resend can cross from one version to the other.
        return self.path in {"NN", "NNR", "RR"} or (self.path in {"BN", "BR", "NR", "BNR"} and self.fault == "dup")

    def rank(self) -> tuple:
        return len(self.path), MIXES.index(self.mix), FAULTS.index(self.fault), self.point


@dataclass
class Outcome:
    reached: bool = True
    failed: dict = field(default_factory=dict)  # requirement -> what was seen
    balances: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)
    views: dict = field(default_factory=dict)


@dataclass
class Tally:
    total: int = 0
    failed: int = 0

    def add(self, bad: bool) -> None:
        self.total += 1
        self.failed += bad


def money(cents) -> str:
    return f"${cents / 100:,.2f}" if isinstance(cents, (int, float)) else str(cents)


def version(place: str) -> str:
    return "New" if place == "N" else "Old"


class World:
    """One throwaway database, the workers that use it and the queue in front of it."""

    def __init__(self, release: Release, trace: bool, deadline: float):
        self.release, self.trace, self.deadline = release, trace, deadline
        self.handlers = {"old": release.handler("old"), "new": release.handler("new")}
        self.steps: list[dict] = []
        self.published: list[tuple] = []
        self.acked: set[str] = set()
        self.delivered: set[str] = set()
        self.errors: list[str] = []
        self.denied = ""
        self.ticks = 0
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.execute("PRAGMA max_page_count = 512")
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 50_000)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        self.db.execute("CREATE TEMP TABLE drill_event (tenant_id, account_no, event_id, amount_cents)")
        self.db.execute("CREATE TEMP TABLE drill_published (tenant_id, event_id)")
        self.db.set_authorizer(self._authorize)
        self.db.set_progress_handler(self._tick, 1000)
        for sql in release.script("schema"):
            try:
                self.sql(sql)
            except sqlite3.Error as e:
                raise DrillError(f"@schema does not run: {e}") from e
        try:
            self.db.executemany("INSERT INTO account (tenant_id, account_no, balance_cents) VALUES (?, ?, ?)",
                                [(t, ACCOUNT, OPENING) for t in TENANTS.values()])
            self.db.execute("SELECT tenant_id, account_no, event_id, amount_cents FROM ledger_entry")
        except sqlite3.Error as e:
            raise DrillError("@schema needs account (tenant_id, account_no, balance_cents) and ledger_entry "
                             f"(tenant_id, account_no, event_id, amount_cents): {e}") from e
        self.has_outbox = self._has_outbox()

    def close(self) -> None:
        self.db.close()

    def _has_outbox(self) -> bool:
        return bool(self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'outbox'").fetchone())

    def _authorize(self, action, a, b, _db, _trigger) -> int:
        bad = ""
        if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_CREATE_VTABLE):
            bad = "attached databases and virtual tables"
        elif action == sqlite3.SQLITE_PRAGMA and a not in {"quick_check", "integrity_check"}:
            bad = f"PRAGMA {a}"
        elif action == sqlite3.SQLITE_FUNCTION and b.lower() in DENIED_FUNCTIONS:
            bad = f"{b}()"
        elif action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
                        sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_ALTER_TABLE) and "drill_" in f"{a} {b}".lower():
            bad = "changes to the drill's own tables"
        if bad:
            self.denied = bad
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    def _tick(self) -> int:
        self.ticks += 1000
        return self.ticks > OP_LIMIT or time.monotonic() > self.deadline

    def sql(self, sql: str, params: dict | None = None) -> tuple[int, bool]:
        """Rows changed, and whether a row came back."""
        self.ticks = 0
        before = self.db.total_changes
        try:
            found = bool(self.db.execute(sql, params or {}).fetchmany(1))
        except (sqlite3.Error, MemoryError) as e:
            words = str(e)
            if self.denied:
                raise DrillError(f"The drill does not allow {self.denied}.") from e
            if "interrupted" in words or isinstance(e, MemoryError):
                raise DrillError(f"This statement does too much work for a drill: {bare(sql)[:60]}") from e
            if "syntax error" in words or "incomplete input" in words or "not supply a value" in words:
                raise DrillError(f"{words} in: {bare(sql)[:60]}") from e
            raise
        return self.db.total_changes - before, found

    def note(self, who: str, what: str, sql: str = "", kind: str = "step") -> None:
        if self.trace:
            self.steps.append({"who": who, "what": what, "sql": sql, "kind": kind,
                               "uncommitted": self.db.in_transaction, "state": self.snapshot()})

    def snapshot(self) -> dict:
        out = {}
        for key, tenant in TENANTS.items():
            try:
                entries = self.db.execute("SELECT count(*) FROM ledger_entry WHERE tenant_id = ?", (tenant,)).fetchone()
                balance = self.balance(tenant)
                out[key] = {"entries": entries[0], "balance": money(balance), "announced": len(self.announced(tenant))}
            except sqlite3.Error:
                out[key] = {"entries": None, "balance": None, "announced": None}
        return out

    def balance(self, tenant: str):
        row = self.db.execute("SELECT balance_cents FROM account WHERE tenant_id = ? AND account_no = ?",
                              (tenant, ACCOUNT)).fetchone()
        return row[0] if row else "no account"

    def announced(self, tenant: str) -> set:
        out = {e for t, e in self.published if t == tenant}
        if self.has_outbox:  # the platform's relay publishes every outbox row in the end
            out |= {r[0] for r in self.db.execute("SELECT event_id FROM outbox WHERE tenant_id = ?", (tenant,))}
        return out

    def script(self, name: str) -> bool:
        who = "Migration" if name == "migrate" else "Rollback"
        self.db.execute("BEGIN")
        for sql in self.release.script(name):
            try:
                self.sql(sql)
            except sqlite3.Error as e:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                self.errors.append(f"The {who.lower()} script stops: {e}")
                self.note(who, f"Stops: {e}", sql, "error")
                return False
            self.note(who, "Runs", sql, "script")
        self.db.execute("COMMIT")
        return True

    def move(self, start: str, end: str) -> bool:
        todo = {("", "M"): ["migrate"], ("", "N"): ["migrate"], ("", "R"): ["migrate", "rollback"],
                ("B", "M"): ["migrate"], ("B", "N"): ["migrate"], ("B", "R"): ["migrate", "rollback"],
                ("M", "R"): ["rollback"], ("N", "R"): ["rollback"]}.get((start, end), [])
        return all(self.script(name) for name in todo)

    def work(self, event: str, place: str, who: str, stop: int = 0) -> Iterator[str]:
        """A worker on one delivery. Yields 'stopped' at the fault point, then ends with done or error."""
        steps: list[Step] = self.handlers["new" if place == "N" else "old"]
        params = EVENTS[event]
        self.delivered.add(event)
        changed, found, i = 0, False, 0
        while i < len(steps):
            if stop and i == stop:
                stop = 0
                yield "stopped"
            s = steps[i]
            try:
                if s.kind == "sql":
                    changed, found = self.sql(s.sql, params)
                    rows = f"{changed} row{'' if changed == 1 else 's'} changed"
                    self.note(who, ("Found a row" if found else rows) if changed or not found else rows, s.sql)
                elif s.kind in ("begin", "commit"):
                    self.db.execute(s.kind.upper())
                    self.note(who, s.kind.upper(), s.sql)
                elif s.kind == "publish":
                    self.published.append((params["tenant_id"], params["event_id"]))
                    self.note(who, "Announces the deposit", s.sql)
                elif s.kind == "ack":
                    self.acked.add(event)
                    self.note(who, "Tells the queue it is done", s.sql)
                elif (changed == 0) if s.kind == "skip_unchanged" else found:
                    if self.db.in_transaction:
                        self.db.execute("COMMIT")
                    self.acked.add(event)
                    self.note(who, "Treats it as a duplicate and tells the queue it is done", s.sql)
                    break
            except sqlite3.Error as e:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                version = "new" if place == "N" else "old"
                words = f"The {version} version stops: {e}"
                if words not in self.errors:
                    self.errors.append(words)
                self.note(who, f"Stops: {e}", s.sql, "error")
                yield "error"
                return
            i += 1
        yield "done"

    def deliver(self, event: str, place: str, who: str) -> None:
        for _ in range(2):  # a handler that throws gets the deposit again
            if next(self.work(event, place, who)) == "done":
                return

    def judge(self) -> Outcome:
        out = Outcome(steps=self.steps)
        stuck = sorted(self.delivered - self.acked)
        script_error = next((e for e in self.errors if "script stops" in e), "")
        if script_error or stuck:
            detail = script_error or self.errors[-1]
            out.failed["runs"] = detail if script_error else f"{detail}. The deposit goes back to the queue every time"
        if script_error:
            out.views = {k: (script_error,) for k in TENANTS}
            return out
        sent = [EVENTS[e] for e in EVENTS if e in self.delivered]
        try:
            for key, tenant in TENANTS.items():
                rows = self.db.execute("SELECT account_no, event_id, amount_cents FROM ledger_entry "
                                       "WHERE tenant_id = ? LIMIT 50", (tenant,)).fetchall()
                balance, told = self.balance(tenant), self.announced(tenant)
                out.balances[key] = balance
                mine = {e["event_id"]: e for e in sent if e["tenant_id"] == tenant}
                counts = {e: sum(r[1] == e for r in rows) for e in mine}
                waiting = {EVENTS[e]["event_id"] for e in stuck if EVENTS[e]["tenant_id"] == tenant}
                out.views[key] = (tuple(sorted(map(repr, rows))), balance, tuple(sorted(told)), tuple(sorted(waiting)),
                                  tuple(self.errors) if waiting else ())
                due = OPENING + sum(e["amount_cents"] for e in mine.values())
                shows = f"Account {ACCOUNT} shows {money(balance)}; it should show {money(due)}"
                for e, n in counts.items():
                    if n > 1:
                        out.failed.setdefault("once", f"{e} has {n} ledger entries. {shows}")
                    elif n == 0 and e not in waiting:
                        out.failed.setdefault("lost", f"The queue was told {e} is done, but the ledger has no entry. {shows}")
                    if n and e not in told:
                        out.failed.setdefault("told", f"{e} is in the ledger, but nothing was ever announced for it")
                wrong = [r for r in rows if r[1] not in mine or (r[0], r[2]) != (ACCOUNT, mine[r[1]]["amount_cents"])]
                if wrong:
                    account, event, amount = wrong[0]
                    out.failed.setdefault("balance", "The ledger has an entry no deposit asked for: "
                                                     f"{event}, {money(amount)}, on account {account}")
                elif balance != (booked := OPENING + sum(r[2] for r in rows)):
                    out.failed.setdefault("balance", f"Account {ACCOUNT} shows {money(balance)}, "
                                                     f"but its ledger entries add up to {money(booked)}")
        except sqlite3.Error as e:
            out.failed["shape"] = f"A report or another service that reads these tables stops: {e}"
            out.views = {k: ("unreadable",) for k in TENANTS}
        self._own_checks(out, sent)
        return out

    def _own_checks(self, out: Outcome, sent: list[dict]) -> None:
        if not self.release.checks:
            return
        self.db.set_authorizer(None)
        self.db.executemany("INSERT INTO temp.drill_event VALUES (:tenant_id, :account_no, :event_id, :amount_cents)",
                            sent)
        self.db.executemany("INSERT INTO temp.drill_published VALUES (?, ?)", self.published)
        self.db.set_authorizer(self._authorize)
        for i, (_, sql) in enumerate(self.release.checks, 1):
            try:
                if self.sql(sql)[1]:
                    out.failed[f"check{i}"] = "The query returned a row"
            except sqlite3.Error as e:
                out.failed[f"check{i}"] = f"The query stops: {e}"


def _play(release: Release, s: Schedule, trace: bool, deadline: float, events: tuple) -> Outcome:
    world = World(release, trace, deadline)
    try:
        first, second, *last = s.path
        single = s.fault == "none"
        if not world.move("", first):
            return world.judge()
        if s.mix == "other_before" and "other" in events:
            world.deliver("other", first, f"{TENANT_NAMES['B']} deposit")
        worker = None
        if "main" in events:
            if s.fault in ("none", "dup"):
                world.deliver("main", first, f"{version(first)}, 1st delivery")
                if s.fault == "dup" and "main" in world.acked:
                    world.note("Queue", "A late resend: the same deposit arrives again", kind="fault")
            else:
                worker = world.work("main", first, f"{version(first)}, 1st delivery", s.point)
                state = next(worker)
                if state == "done" or (state == "stopped" and s.fault == "pause" and world.db.in_transaction):
                    return Outcome(reached=False)
                if state == "error":
                    worker = None
                elif s.fault == "crash":
                    if world.db.in_transaction:
                        world.db.execute("ROLLBACK")
                    world.note("Queue", "The instance dies here. An open transaction is undone", kind="fault")
                    worker = None
                else:
                    world.note("Queue", "The instance hangs here, so the queue gives the deposit to another",
                               kind="fault")
        if not single and first != second and not world.move(first, second):
            return world.judge()
        if s.mix == "same":
            world.deliver("same", second, "Second real deposit")
        if s.mix == "other_after" and "other" in events:
            world.deliver("other", second, f"{TENANT_NAMES['B']} deposit")
        if "main" in events and not single:
            died_after_ack = s.fault == "crash" and "main" in world.acked
            if not died_after_ack:
                world.deliver("main", second, f"{version(second)}, 2nd delivery")
            if worker:
                world.note("Queue", "The hanging instance wakes up and goes on", kind="fault")
                next(worker)
        if last:
            if not world.move(second, last[0]):
                return world.judge()
            world.note("Queue", "A late resend: the same deposit arrives again", kind="fault")
            world.deliver("main", last[0], f"{version(last[0])}, 3rd delivery")
        return world.judge()
    finally:
        world.close()


def run(release: Release, s: Schedule, trace: bool = False, deadline: float | None = None,
        cache: dict | None = None) -> Outcome:
    deadline = deadline or time.monotonic() + SECONDS
    cache = {} if cache is None else cache
    if s.mix in ("solo", "same"):
        return _play(release, s, trace, deadline, ("main",))
    both = _play(release, s, trace, deadline, ("main", "other"))
    if not both.reached:
        return both
    # Isolation is measured, not guessed: each institution must end exactly as it does when it is alone.
    solo_key = Schedule(s.path, s.fault, s.point).id
    if solo_key not in cache:
        cache[solo_key] = _play(release, Schedule(s.path, s.fault, s.point), False, deadline, ("main",))
    other_key = f"other-{s.path}-{s.mix}-{s.fault == 'none'}"
    if other_key not in cache:
        cache[other_key] = _play(release, Schedule(s.path, "none" if s.fault == "none" else "dup", 0, s.mix), False,
                                 deadline, ("other",))
    alone = {"A": cache[solo_key], "B": cache[other_key]}
    seen = both.failed
    both.failed = {k: v for k, v in seen.items() if k in alone["A"].failed or k in alone["B"].failed
                   or k.startswith("check")}
    # A script that already stops with one institution alone is that failure, not a second one.
    script_stops = any(len(a.views.get("A", ())) == 1 for a in alone.values())
    changed = [] if script_stops else [k for k in TENANTS if both.views.get(k) != alone[k].views.get(k)]
    if changed:
        k = changed[0]
        words = f"{TENANT_NAMES[k]} ends differently when {TENANT_NAMES['B' if k == 'A' else 'A']} is on the platform"
        if k in both.balances and k in alone[k].balances:
            words += (f". Its account {ACCOUNT} shows {money(both.balances[k])}; alone on the platform it shows "
                      f"{money(alone[k].balances[k])}")
        both.failed["apart"] = words
    return both


def schedules(release: Release) -> Iterator[Schedule]:
    size = {"old": len(release.handler("old")), "new": len(release.handler("new"))}
    for path in PATHS + LONG_PATHS:
        length = size["new" if path[0] == "N" else "old"]
        faults = [("none", 0)] if path[0] == path[1] else []
        faults += [("crash", p) for p in range(1, length)] + [("dup", 0)]
        if path[1] != "R" or path == "RR":  # a rollback stops hanging instances first
            faults += [("pause", p) for p in range(1, length)]
        for fault, point in faults:
            for mix in MIXES if len(path) == 2 else ("solo", "other_before"):
                yield Schedule(path, fault, point, mix)


@dataclass
class Result:
    release: Release
    cells: dict
    plans: dict  # plan -> way -> Tally
    plan_cells: dict  # plan -> cell -> Tally
    requirements: dict  # plan -> requirement -> Tally
    examples: dict  # plan -> cell -> requirement -> schedule
    seen: dict  # schedule id -> requirement -> words
    total: int = 0
    failed: int = 0

    def titles(self) -> dict:
        return REQUIREMENTS | {f"check{i}": w for i, (w, _) in enumerate(self.release.checks, 1)}

    def proof(self, plan: str) -> Schedule | None:
        """One telling case to replay when a plan has no failure left to show."""
        if not self.passes(plan):
            return None
        if plan == "drain":
            return Schedule("BN", "dup")
        before_ack = [s.kind for s in self.release.handler("old")].index("ack")
        return Schedule("MN", "crash", before_ack)

    def best(self, plan: str) -> dict:
        """The simplest failing case for each requirement that fails, in the order requirements are listed."""
        out = {}
        for r in self.requirements[plan]:
            found = [reqs[r] for reqs in self.examples[plan].values() if r in reqs]
            if found:
                out[r] = min(found, key=lambda s: (s.rank(), s.path))
        return out

    def passes(self, plan: str | None = None) -> bool:
        return all(t.failed == 0 for p, ways in self.plans.items() if plan in (None, p) for t in ways.values())

    def as_dict(self) -> dict:
        return {
            "total": self.total, "failed": self.failed,
            "today": vars(self.cells["BB"]),
            "plans": {p: {
                "label": PLANS[p],
                **{way: vars(t) for way, t in ways.items()},
                "cells": {k: vars(v) for k, v in self.plan_cells[p].items()},
                "requirements": [{"key": r, "label": self.titles()[r], **vars(t)}
                                 for r, t in self.requirements[p].items()],
                "best": {r: s.id for r, s in self.best(p).items()},
                "examples": {path: {r: s.id for r, s in reqs.items()} for path, reqs in self.examples[p].items()},
            } for p, ways in self.plans.items()},
        }


def drill(release: Release, stop_at_first: bool = False, deadline: float | None = None) -> Result:
    deadline = deadline or time.monotonic() + SECONDS
    names = list(REQUIREMENTS) + [f"check{i}" for i in range(1, len(release.checks) + 1)]
    result = Result(release, {p: Tally() for p in PATHS},
                    {p: {"forward": Tally(), "back": Tally()} for p in PLANS}, {p: {} for p in PLANS},
                    {p: {r: Tally() for r in names} for p in PLANS}, {p: {} for p in PLANS}, {})
    cache: dict = {}
    for s in schedules(release):
        if time.monotonic() > deadline:
            raise DrillError(f"The drill did not finish within {SECONDS:.0f} seconds. Make the statements lighter.")
        out = run(release, s, deadline=deadline, cache=cache)
        if s.mix == "solo":
            cache[s.id] = out
        if not out.reached:
            continue
        bad = bool(out.failed)
        result.total += 1
        result.failed += bad
        result.cells[s.cell].add(bad)
        if bad:
            result.seen[s.id] = out.failed
        for plan in PLANS:
            if not s.in_plan(plan):
                continue
            result.plans[plan][s.way].add(bad)
            result.plan_cells[plan].setdefault(s.cell, Tally()).add(bad)
            for r in names:
                result.requirements[plan][r].add(r in out.failed)
                if r in out.failed:
                    best = result.examples[plan].setdefault(s.cell, {})
                    if r not in best or s.rank() < best[r].rank():
                        best[r] = s
        if stop_at_first and bad and s.path != "BB":
            break
    return result
