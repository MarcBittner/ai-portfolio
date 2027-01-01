"""The two alarm systems. Each has its own sqlite store and moves only when the recorded day
moves its clock. One class, because they differ in what they are told, and in settings."""
import sqlite3
from dataclasses import dataclass
from datetime import timedelta

from .clock import DAY, at, local
from .data import HELP, LOW_BATTERY, REPORT, SILENT

LABELS = {HELP: "help button", "100": "fall", LOW_BATTERY: "low battery", SILENT: "has not reported"}
OTHER_WORDS = {HELP: "personal emergency", "100": "medical", LOW_BATTERY: "battery trouble",
               SILENT: "fail to report in"}
RESENT_WITHIN = 600


@dataclass(frozen=True, eq=False)
class Alarm:
    desk: str
    account: str
    code: str
    seq: int | None
    due: int | None
    opened: int
    label: str

    @property
    def key(self) -> str:
        # Out of silence there is no message number; the hour it was due stands in.
        tail = f"h{self.due // 3600}" if self.seq is None else str(self.seq)
        return f"{self.account}:{self.code}:{tail}"


class System:
    def __init__(self, name: str, accounts, sweep: int = 1, settings: dict | None = None):
        self.name, self.sweep, self.settings = name, sweep, settings or {}
        dropped = self.settings.get("zero_dropped")
        self.accounts = {a.lstrip("0") if a == dropped else a for a in accounts}
        self.alarms: list[Alarm] = []
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.executescript("""
            CREATE TABLE timer (account TEXT PRIMARY KEY, due INTEGER NOT NULL);
            CREATE INDEX timer_due ON timer (due);
            CREATE TABLE heard (account TEXT PRIMARY KEY, highest INTEGER NOT NULL);
            CREATE TABLE seen (account TEXT, seq INTEGER, code TEXT, at INTEGER,
                               PRIMARY KEY (account, seq, code));
        """)

    def _due_after(self, t: int) -> int:
        if not self.settings.get("wall_clock_day"):
            return t + DAY
        # The planted fault: "same time tomorrow", which is 25 hours on the night the clocks go back.
        d = local(t)
        n = d.date() + timedelta(days=1)
        return at(n.year, n.month, n.day, d.hour, d.minute, d.second)

    def arm(self, account: str, due: int):
        self.db.execute("INSERT OR REPLACE INTO timer VALUES (?, ?)", (account, due))

    def last_report(self, account: str, t: int):
        self.arm(account, self._due_after(t))
        self.db.execute("INSERT OR IGNORE INTO heard VALUES (?, 0)", (account,))

    def forget(self):
        """A restart of a system that keeps its waiting list only in memory."""
        self.db.execute("DELETE FROM timer")
        self.db.execute("DELETE FROM heard")

    def advance(self, t: int) -> list[Alarm]:
        latest = t // self.sweep * self.sweep
        rows = self.db.execute("SELECT account, due FROM timer WHERE due <= ? ORDER BY due, account",
                               (latest,)).fetchall()
        self.db.execute("DELETE FROM timer WHERE due <= ?", (latest,))
        return [self._open(acct, SILENT, None, due, -(-due // self.sweep) * self.sweep) for acct, due in rows]

    def _open(self, account, code, seq, due, opened) -> Alarm:
        labels = OTHER_WORDS if self.settings.get("other_words") else LABELS
        alarm = Alarm(self.name, account, code, seq, due, opened, labels[code])
        self.alarms.append(alarm)
        return alarm

    def receive(self, m: dict, now: int) -> list[Alarm]:
        acct, code, seq = m["acct"], m["code"], m["seq"]
        if acct not in self.accounts:
            return []
        known = self.db.execute("SELECT highest FROM heard WHERE account = ?", (acct,)).fetchone()
        if self.settings.get("numbers_only_rise") and known and 0 < seq <= known[0]:
            return []
        before = self.db.execute("SELECT at FROM seen WHERE account = ? AND seq = ? AND code = ?",
                                 (acct, seq, code)).fetchone()
        if before and now - before[0] < RESENT_WITHIN:
            return []
        self.db.execute("INSERT OR REPLACE INTO seen VALUES (?, ?, ?, ?)", (acct, seq, code, now))
        # The waiting starts at the message's own receipt time, plus this system's delay if it has one.
        stamp = m["t"] + self.settings.get("delay", {}).get(acct, 0)
        # A system that has never heard a button starts to wait at whatever it hears first.
        if code == REPORT or not known or self.settings.get("any_signal_counts"):
            self.arm(acct, self._due_after(stamp))
        self.db.execute("INSERT INTO heard VALUES (?, ?) ON CONFLICT (account) DO UPDATE SET highest = ?",
                        (acct, seq, seq))
        if code == REPORT:
            return []
        merge = self.settings.get("merge_within")
        if merge and any(a.account == acct and a.code == code and now - a.opened <= merge for a in self.alarms):
            return []
        return [self._open(acct, code, seq, None, now)]
