"""Runs one split transaction on two SQLite databases, breaks it at a chosen point, recovers, and counts the writes."""
import sqlite3
from dataclasses import dataclass, field
from functools import lru_cache

DESIGNS = ("call", "retry", "outbox", "reserve")
FAILURES = ("none", "caller_stops", "other_down", "reply_lost", "stops_after_reply", "row_changes")
KEY = "op-1"


class Broken(Exception):
    pass


class Side:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.executescript("""
            CREATE TABLE writes (step INTEGER NOT NULL);
            CREATE TABLE outbox (op_key TEXT PRIMARY KEY, sent INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE inbox (op_key TEXT PRIMARY KEY);
            CREATE TABLE decided_row (version INTEGER NOT NULL, held_by TEXT);
            INSERT INTO decided_row VALUES (1, NULL);
        """)

    def begin(self) -> None:
        self.db.execute("BEGIN IMMEDIATE")

    def commit(self) -> None:
        self.db.execute("COMMIT")

    def crash(self) -> None:
        if self.db.in_transaction:
            self.db.execute("ROLLBACK")

    def write(self, steps: int, repeatable: bool = False) -> None:
        if repeatable:
            self.db.execute("DELETE FROM writes")
        self.db.executemany("INSERT INTO writes VALUES (?)", [(n,) for n in range(steps)])

    def counts(self, steps: int) -> tuple[int, ...]:
        return tuple(self.db.execute("SELECT count(*) FROM writes WHERE step = ?", (n,)).fetchone()[0]
                     for n in range(steps))

    def version(self) -> int:
        return self.db.execute("SELECT version FROM decided_row").fetchone()[0]

    def held(self) -> bool:
        return self.db.execute("SELECT held_by FROM decided_row").fetchone()[0] is not None


@dataclass(frozen=True)
class Run:
    failure: str
    state: str
    local: tuple[int, ...]
    remote: tuple[int, ...]
    held: bool
    steps: tuple[str, ...]


@dataclass
class Scene:
    failure: str
    local: int
    remote: int
    decision: bool
    repeatable: bool = False
    here: Side = field(default_factory=Side)
    there: Side = field(default_factory=Side)
    steps: list[str] = field(default_factory=list)
    read_version: int | None = None
    stale: bool = False

    def say(self, text: str) -> None:
        self.steps.append(text)

    def breaks(self, failure: str) -> bool:
        """A failure happens once; what runs after it is the recovery."""
        if self.failure != failure:
            return False
        self.failure = "done"
        return True

    def read(self) -> None:
        if self.decision:
            self.read_version = self.there.version()
            self.say("Caller reads the row it decides on, without a lock.")

    def someone_changes_the_row(self) -> None:
        if not self.breaks("row_changes"):
            return
        changed = self.there.db.execute("UPDATE decided_row SET version = version + 1 WHERE held_by IS NULL").rowcount
        self.say("Another request changes that row." if changed else
                 "Another request tries to change that row and is told to wait: it is reserved.")

    def check_decision(self) -> None:
        if self.decision and self.there.version() != self.read_version:
            self.stale = True

    def deliver(self, keyed: bool) -> None:
        """One message to the other side; with a key a second delivery changes nothing."""
        if self.breaks("other_down"):
            self.say("The other side is down. The message does not arrive.")
            raise Broken
        there = self.there
        there.begin()
        fresh = not keyed or there.db.execute("INSERT OR IGNORE INTO inbox VALUES (?)", (KEY,)).rowcount == 1
        if fresh:
            there.write(self.remote, self.repeatable)
            there.db.execute("UPDATE decided_row SET held_by = NULL WHERE held_by = ?", (KEY,))
        there.commit()
        self.say("The other side saves its writes." if fresh else
                 "The other side has seen this key. It answers OK and writes nothing.")
        if self.breaks("reply_lost"):
            self.say("The reply is lost.")
            raise Broken

    def call(self) -> None:
        here = self.here
        self.read()
        self.someone_changes_the_row()
        here.begin()
        here.write(self.local)
        self.say("Caller opens its transaction and writes its own tables.")
        if self.breaks("caller_stops"):
            self.say("The caller stops.")
            raise Broken
        if self.remote:
            self.deliver(keyed=False)
        elif self.breaks("other_down") or self.breaks("reply_lost"):
            raise Broken
        if self.breaks("stops_after_reply"):
            self.say("The caller stops before its commit.")
            raise Broken
        self.check_decision()
        here.commit()
        self.say("Caller commits.")

    def reserve(self) -> None:
        if self.breaks("other_down"):
            self.say("The other side is down. Nothing is reserved and nothing is written.")
            raise Broken
        self.there.db.execute("UPDATE decided_row SET held_by = ?", (KEY,))
        self.read_version = self.there.version()
        self.say("Caller reserves the row on the other side.")

    def record(self) -> None:
        self.here.begin()
        self.here.write(self.local)
        if self.failure == "caller_stops" and self.there.held():
            self.breaks("caller_stops")
            self.say("The caller stops before its commit.")
            raise Broken
        self.check_decision()
        self.here.db.execute("INSERT INTO outbox (op_key) VALUES (?)", (KEY,))
        self.here.commit()
        self.say("Caller commits its own writes and an outbox row together.")
        if self.breaks("caller_stops"):
            self.say("The caller stops. The outbox row is already saved.")

    def relay(self) -> None:
        for _ in range(3):
            if self.here.db.execute("SELECT 1 FROM outbox WHERE sent = 0").fetchone() is None:
                return
            try:
                self.deliver(keyed=True)
                if self.breaks("stops_after_reply"):
                    self.say("The relay stops before it marks the row as sent.")
                    continue
            except Broken:
                self.say("The outbox row is still unsent, so the relay sends it again.")
                continue
            self.here.db.execute("UPDATE outbox SET sent = 1")
            self.say("The outbox row is marked as sent.")

    def sweep(self) -> None:
        if not self.there.held():
            return
        if self.here.db.execute("SELECT 1 FROM outbox WHERE op_key = ?", (KEY,)).fetchone() is None:
            self.there.db.execute("UPDATE decided_row SET held_by = NULL")
            self.say("The reservation runs out. The caller has no record of this key, so the row is released.")

    def run(self, design: str) -> None:
        if design in ("call", "retry"):
            try:
                self.call()
            except Broken:
                self.here.crash()
                self.say("The caller's own writes are rolled back.")
                if design == "retry":
                    self.say("The caller tries again.")
                    self.call()
            return
        try:
            if design == "reserve":
                self.reserve()
            else:
                self.read()
            self.someone_changes_the_row()
            self.record()
        except Broken:
            self.here.crash()
        self.relay()
        self.sweep()

    def result(self) -> tuple[str, tuple[int, ...], tuple[int, ...]]:
        local, remote = self.here.counts(self.local), self.there.counts(self.remote)
        seen = {*local, *remote}
        if max(seen, default=0) > 1:
            state = "twice"
        elif self.there.held():
            state = "stuck"
        elif len(seen) > 1:
            state = "half"
        elif self.stale:
            state = "stale"
        else:
            state = "whole" if 1 in seen else "nothing"
        return state, local, remote


@lru_cache(maxsize=512)
def drill(design: str, local: int, remote: int, decision: bool, repeatable: bool = False) -> tuple[Run, ...]:
    runs = []
    for failure in FAILURES:
        if failure == "row_changes" and not decision:
            continue
        scene = Scene(failure, local, remote, decision, repeatable)
        scene.run(design)
        state, l_counts, r_counts = scene.result()
        runs.append(Run(failure, state, l_counts, r_counts, scene.there.held(), tuple(scene.steps)))
        scene.here.db.close()
        scene.there.db.close()
    return tuple(runs)


def passes(design: str, local: int, remote: int, decision: bool, repeatable: bool = False) -> bool:
    return all(r.state in ("whole", "nothing") for r in drill(design, local, remote, decision, repeatable))
