"""The one writing action: a proposal opens a ticket only with its own key and unchanged fields."""
import hashlib
import hmac
import json
import os
import sqlite3
import threading

FIELDS = ("action", "summary", "for")
MOST = 2000


class Refused(Exception):
    pass


class Desk:
    def __init__(self):
        self.secret = os.urandom(32)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE ticket (id INTEGER PRIMARY KEY, visitor TEXT, key TEXT UNIQUE, fields TEXT)")

    def propose(self, visitor: str, fields: dict) -> str:
        canonical = json.dumps([visitor, *[str(fields.get(f, "")) for f in FIELDS]], ensure_ascii=False)
        return hmac.new(self.secret, canonical.encode(), hashlib.sha256).hexdigest()

    def open(self, visitor: str, key: str, fields: dict) -> dict:
        if set(fields) != set(FIELDS) or not hmac.compare_digest(self.propose(visitor, fields).encode(), key.encode()):
            raise Refused("These fields are not the ones that were proposed, so no ticket was opened.")
        with self.lock:
            new = self.db.execute("INSERT OR IGNORE INTO ticket (visitor, key, fields) VALUES (?, ?, ?)",
                                  (visitor, key, json.dumps(fields))).rowcount == 1
            self.db.execute("DELETE FROM ticket WHERE id <= (SELECT max(id) FROM ticket) - ?", (MOST,))
            number = self.db.execute("SELECT count(*) FROM ticket WHERE visitor = ? AND id <= "
                                     "(SELECT id FROM ticket WHERE key = ?)", (visitor, key)).fetchone()[0]
        return {"ticket": number, "created": new}

    def count(self, visitor: str) -> int:
        with self.lock:
            return self.db.execute("SELECT count(*) FROM ticket WHERE visitor = ?", (visitor,)).fetchone()[0]

    def reset(self, visitor: str) -> None:
        with self.lock:
            self.db.execute("DELETE FROM ticket WHERE visitor = ?", (visitor,))
