"""The front door and the run: every signal goes to both systems, one line of a shared table
says which of them rings, and the recorded day drives both clocks."""
import sqlite3
from dataclasses import dataclass, field

from . import dc09
from .data import HELP
from .systems import Alarm, System

COPY_BEFORE_MOVE = 600
NEW_SWEEP = 5
GROUP = 3


class Table:
    """The one thing the two desks share: who is in charge of each group, and which alarms
    already have somebody calling."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.executescript("""
            CREATE TABLE route (grp INTEGER PRIMARY KEY, in_charge TEXT NOT NULL);
            CREATE TABLE claim (key TEXT PRIMARY KEY, desk TEXT NOT NULL, at INTEGER NOT NULL);
            INSERT INTO route VALUES (1,'new'),(2,'new'),(3,'old'),(4,'old'),(5,'old'),(6,'old');
        """)

    def put_in_charge(self, desk: str):
        try:
            self.db.execute("UPDATE route SET in_charge = ? WHERE grp = ?", (desk, GROUP))
        except sqlite3.Error:
            pass

    def may_ring(self, desk: str, key: str, at: int) -> bool:
        try:
            if self.db.execute("SELECT in_charge FROM route WHERE grp = ?", (GROUP,)).fetchone()[0] != desk:
                return False
            self.db.execute("INSERT INTO claim VALUES (?, ?, ?)", (key, desk, at))
            return True
        except sqlite3.IntegrityError:
            return False
        except sqlite3.Error:
            # Without the table nobody can know who calls. Twice is a nuisance, never is a disaster.
            return True


@dataclass(frozen=True, eq=False)
class Ring:
    desk: str
    alarm: Alarm
    at: int


@dataclass
class Result:
    old: System
    new: System
    start: int
    rings: list[Ring] = field(default_factory=list)
    refused: int = 0
    replies: list[bytes] = field(default_factory=list)  # what the front door answered the devices
    orphaned: list[Alarm] = field(default_factory=list)
    replayed: int = 0

    def calls(self) -> list[tuple[str, int]]:
        """Accounts with more than one press in one call."""
        presses: dict[str, list[int]] = {}
        for a in self.old.alarms:
            if a.code == HELP:
                presses.setdefault(a.account, []).append(a.opened)
        return [(acct, len(t)) for acct, t in presses.items() if len(t) > 1 and max(t) - min(t) <= 60]


def play(day: dict, settings: dict, turn: int | None = None, table: Table | None = None) -> Result:
    """Play one day to both systems. `settings` describes the new system and what moved with the
    buttons; `turn` is the moment the group is handed back to the old system."""
    start, end, mode = day["start"], day["end"], settings["mode"]
    copy_at = start - COPY_BEFORE_MOVE
    accounts = [b["account"] for b in day["buttons"]]
    old = System("old", accounts)
    new = System("new", accounts, settings.get("sweep", NEW_SWEEP), settings)
    table = table or Table()
    result = Result(old, new, start)
    known = [b for b in day["buttons"] if b["last_report"] is not None]
    for b in known:
        old.last_report(b["account"], b["last_report"])
    for a in day["open"]:
        alarm = old._open(a["account"], a["code"], a["seq"], None, a["opened"])
        if table.may_ring("old", alarm.key, a["opened"]):
            result.rings.append(Ring("old", alarm, a["opened"]))

    def offer(alarm: Alarm, at: int):
        if table.may_ring(alarm.desk, alarm.key, at):
            result.rings.append(Ring(alarm.desk, alarm, at))

    def advance(t: int):
        due = old.advance(t) + (new.advance(t) if moved else [])
        for alarm in sorted(due, key=lambda a: a.opened):
            offer(alarm, alarm.opened)

    # (time, order, what, item). Order settles things that happen in the same second.
    steps = [(start, 0, "move", None)]
    delays = settings.get("delay", {})
    for e in day["events"]:
        steps.append((e["t"], 2, "door", e))
    if turn is not None:
        steps.append((turn, 1, "turn", None))
    if "restart_at" in settings:
        steps.append((settings["restart_at"], 1, "restart", None))
    steps.sort(key=lambda s: (s[0], s[1]))

    moved = False
    before_move: list[dict] = []
    later: list[tuple[int, dict]] = []

    def to_new(m: dict, now: int):
        for alarm in new.receive(m, now):
            offer(alarm, now)

    for t, _, what, e in steps:
        while later and later[0][0] <= t:
            now, m = later.pop(0)
            advance(now)
            to_new(m, now)
        advance(t)
        if what == "move":
            moved = True
            if mode == 2:
                for acct in accounts:
                    new.last_report(acct, start)
            elif mode == 3:
                # The list was copied ten minutes before the move; what came in since is played in again.
                for b in known:
                    if b["last_report"] <= copy_at:
                        new.last_report(b["account"], b["last_report"])
                if not settings.get("no_replay"):
                    for m in before_move:
                        if m["t"] > copy_at:
                            new.receive(m, m["t"])
                            result.replayed += 1
            if settings.get("open_handed_over"):
                result.orphaned = [a for a in old.alarms if a.opened < start]
            table.put_in_charge("new")
        elif what == "turn":
            table.put_in_charge("old")
            for alarm in old.alarms:
                offer(alarm, t)
        elif what == "restart":
            new.forget()
        else:
            try:
                m = dc09.parse(dc09.frame(e) if not e["damaged"] else dc09.frame(e)[:-4])
            except dc09.Refused:
                result.refused += 1
                result.replies.append(dc09.nak())
                continue
            result.replies.append(dc09.ack(m))
            for alarm in old.receive(m, t):
                offer(alarm, t)
            if not moved:
                before_move.append(m)
            elif m["acct"] in delays:
                later.append((t + delays[m["acct"]], m))
                later.sort(key=lambda x: x[0])
            else:
                to_new(m, t)
    for now, m in later:
        advance(now)
        to_new(m, now)
    advance(end)
    return result
