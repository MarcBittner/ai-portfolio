"""Five made-up systems, their SQLite databases and nine nights of real SQL dumps each."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta

from restoreproof import checks

NIGHTS = 9
LAST_BACKUP_HOURS_AGO = 10
STALE_HOURS = 7 * 24
CUT_AT = 0.62


@dataclass(frozen=True)
class System:
    id: str
    name: str
    owner: str
    tables: tuple[str, str]
    promise_hours: int
    last_proven_days_ago: int | None
    fault: str | None = None


SYSTEMS = (
    System("billing", "Billing", "Billing team", ("invoices", "payments"), 24, 96, "cut"),
    System("production", "Well production data", "Data platform team",
           ("readings", "wells"), 24, None, "stale"),
    System("signin", "Customer sign-in", "Identity team", ("accounts", "sessions"), 24, 41),
    System("forecast", "Forecast results", "Forecasting team", ("forecasts", "runs"), 48, 63),
    System("usage", "API usage log", "API team", ("calls", "clients"), 24, None),
)

FAULTS = {
    "cut": "Last night\u2019s Billing file is cut off, as if the upload stopped part way.",
    "stale": "The Well production data backups of the last 7 days were taken from a copy of the "
    "database that had stopped updating.",
}


def _live(system: System, now: datetime) -> sqlite3.Connection:
    """The running database: a record every ten minutes and one every six hours, for 40 days."""
    con = sqlite3.connect(":memory:")
    for table, minutes in zip(system.tables, (10, 360), strict=True):
        con.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, amount INTEGER, recorded_at TEXT)")
        total = 40 * 24 * 60 // minutes
        start = now - timedelta(minutes=total * minutes)
        con.executemany(
            f"INSERT INTO {table} VALUES (?, ?, ?)",
            ((i, i * 7919 % 10007, _iso(start + timedelta(minutes=i * minutes))) for i in range(1, total + 1)),
        )
    con.commit()
    return con


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _as_of(live: sqlite3.Connection, system: System, moment: datetime) -> sqlite3.Connection:
    copy = sqlite3.connect(":memory:")
    live.backup(copy)
    for table in system.tables:
        copy.execute(f"DELETE FROM {table} WHERE recorded_at > ?", (_iso(moment),))
    copy.commit()
    return copy


class Sample:
    def __init__(self, now: datetime):
        self.now = now
        self.live_rows: dict[str, int] = {}
        # Per system and night: the dump text and the numbers written down with it.
        self.backups: dict[tuple[str, int], tuple[str, dict]] = {}
        frozen = now - timedelta(hours=STALE_HOURS)
        for system in SYSTEMS:
            live = _live(system, now)
            self.live_rows[system.id] = sum(t["rows"] for t in checks.numbers(live).values())
            for night in range(NIGHTS):
                self._back_up(live, system, night, frozen)
            live.close()

    def taken_at(self, night: int) -> datetime:
        return self.now - timedelta(hours=LAST_BACKUP_HOURS_AGO + 24 * night)

    def _back_up(self, live, system: System, night: int, frozen: datetime) -> None:
        taken = self.taken_at(night)
        # The numbers come from the running database, the dump from whatever the job read.
        truth = _as_of(live, system, taken)
        read = _as_of(live, system, frozen) if system.fault == "stale" and taken > frozen else truth
        text = checks.dump(read)
        if system.fault == "cut" and night == 0:
            text = text[: int(len(text) * CUT_AT)]
        self.backups[system.id, night] = (text, checks.numbers(truth))
        if read is not truth:
            read.close()
        truth.close()

    def size(self, system_id: str, night: int) -> int:
        return len(self.backups[system_id, night][0].encode())

    def check(self, system: System, night: int) -> dict:
        text, written = self.backups[system.id, night]
        return checks.check_backup(
            text, written, promise_hours=system.promise_hours, now=_iso(self.now)
        )
