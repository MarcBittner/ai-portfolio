import sqlite3
import threading
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        con = sqlite3.connect(":memory:", check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        with self.lock:
            self.con = con

    def rows(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.con.execute(sql, args)]

    def run(self, sql: str, *args) -> None:
        with self.lock, self.con:
            self.con.execute(sql, args)
