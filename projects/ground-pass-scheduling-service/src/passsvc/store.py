"""One SQLite database per visitor. Every tenant read filters on mission; antenna conflicts are checked across all."""
import sqlite3
import threading

from . import scheduler

SCHEMA = """
create table booking(id integer primary key, mission text not null, satellite text, pass_id text unique,
  antenna text, start integer, "end" integer, planned_gb real);
create table audit(id integer primary key, mission text not null, action text, detail text);
"""


class Store:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()
        self.plans: dict[str, dict] = {}

    def audit(self, mission: str, action: str, detail: str) -> None:
        with self.lock, self.db:
            self.db.execute("insert into audit(mission, action, detail) values (?,?,?)", (mission, action, detail))

    def all_bookings(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute("select * from booking order by start")]

    def bookings(self, mission: str) -> list[dict]:
        with self.lock:
            q = "select * from booking where mission = ? order by start"
            return [dict(r) for r in self.db.execute(q, (mission,))]

    def trail(self, mission: str) -> list[dict]:
        with self.lock:
            q = "select action, detail from audit where mission = ? order by id desc limit 20"
            return [dict(r) for r in self.db.execute(q, (mission,))]

    def book(self, mission: str, contacts: list[dict]) -> None:
        """All contacts or none: a conflict on any one books nothing."""
        with self.lock, self.db:
            taken = self.all_bookings()
            for c in contacts:
                if any(scheduler.overlaps(c, t) for t in taken):
                    raise ValueError(f"antenna {c['antenna']} was booked while this plan waited; plan again")
            for c in contacts:
                self.db.execute(
                    'insert into booking(mission, satellite, pass_id, antenna, start, "end", planned_gb) values (?,?,?,?,?,?,?)',
                    (mission, c["satellite"], c["id"], c["antenna"], c["start"], c["end"], c["planned_gb"]))
