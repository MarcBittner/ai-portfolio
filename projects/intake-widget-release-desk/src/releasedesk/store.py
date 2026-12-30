"""In-memory SQLite, one visitor's rows invisible to another. Migrations run in order at start."""
from __future__ import annotations

import json
import sqlite3
import threading

MIGRATIONS = [
    """CREATE TABLE encounter (id INTEGER PRIMARY KEY, session TEXT NOT NULL, request_key TEXT NOT NULL,
       urgency TEXT NOT NULL, body TEXT NOT NULL, UNIQUE (session, request_key))""",
    "CREATE INDEX encounter_session ON encounter (session)",
    """CREATE TABLE delivery (encounter_id INTEGER NOT NULL REFERENCES encounter(id) ON DELETE CASCADE,
       attempt INTEGER NOT NULL, outcome TEXT NOT NULL, PRIMARY KEY (encounter_id, attempt))""",
]
PER_SESSION, TOTAL = 20, 2000

RED_FLAGS = ("chest pain", "short of breath", "cannot breathe", "can't breathe", "fainted", "suicid", "stroke")

SEEDS = [
    {"chief_complaint": "Chest pain when climbing stairs", "symptom_days": 1, "allergies": "penicillin", "pharmacy": "Corner Pharmacy", "consent": True},
    {"chief_complaint": "Itchy rash on both arms", "symptom_days": 5, "allergies": "none", "consent": True},
    {"chief_complaint": "Refill of a long-standing prescription", "symptom_days": 0, "allergies": "latex", "pharmacy": "Harbor Drugs", "consent": True},
]


def triage(complaint: str) -> str:
    return "urgent" if any(flag in complaint.lower() for flag in RED_FLAGS) else "routine"


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("PRAGMA foreign_keys = ON")
        for step in MIGRATIONS:
            self.db.execute(step)

    def _insert(self, session: str, key: str, body: dict) -> int:
        cur = self.db.execute("INSERT INTO encounter (session, request_key, urgency, body) VALUES (?, ?, ?, ?)",
                              (session, key, triage(body["chief_complaint"]), json.dumps(body)))
        return cur.lastrowid

    def _seed(self, session: str) -> None:
        if not self.db.execute("SELECT 1 FROM encounter WHERE session = ?", (session,)).fetchone():
            for i, body in enumerate(SEEDS):
                self._insert(session, f"seed-{i}", body)

    def add(self, session: str, key: str, body: dict) -> tuple[dict, bool]:
        with self.lock, self.db:
            self._seed(session)
            row = self.db.execute("SELECT id FROM encounter WHERE session = ? AND request_key = ?", (session, key)).fetchone()
            if row:
                return self._get(session, row[0]), False
            new = self._insert(session, key, body)
            self.db.execute("DELETE FROM encounter WHERE session = ? AND id NOT IN (SELECT id FROM encounter WHERE session = ? ORDER BY id DESC LIMIT ?)", (session, session, PER_SESSION))
            self.db.execute("DELETE FROM encounter WHERE id NOT IN (SELECT id FROM encounter ORDER BY id DESC LIMIT ?)", (TOTAL,))
            return self._get(session, new), True

    def _get(self, session: str, encounter_id: int) -> dict | None:
        row = self.db.execute("SELECT id, urgency, body FROM encounter WHERE session = ? AND id = ?", (session, encounter_id)).fetchone()
        if not row:
            return None
        attempts = self.db.execute("SELECT attempt, outcome FROM delivery WHERE encounter_id = ? ORDER BY attempt", (row[0],)).fetchall()
        return {"id": row[0], "urgency": row[1], **json.loads(row[2]), "attempts": [{"attempt": a, "outcome": o} for a, o in attempts]}

    def get(self, session: str, encounter_id: int) -> dict | None:
        with self.lock, self.db:
            self._seed(session)
            return self._get(session, encounter_id)

    def list(self, session: str) -> list[dict]:
        with self.lock, self.db:
            self._seed(session)
            ids = self.db.execute("SELECT id FROM encounter WHERE session = ? ORDER BY urgency = 'urgent' DESC, id DESC", (session,)).fetchall()
            return [self._get(session, i) for (i,) in ids]

    def deliver(self, session: str, encounter_id: int) -> dict | None:
        """The made-up partner times out on the first try; a delivered record is never sent twice."""
        with self.lock, self.db:
            enc = self._get(session, encounter_id)
            if not enc:
                return None
            done = [a["outcome"] for a in enc["attempts"]]
            if "delivered" not in done:
                outcome = "delivered" if done else "timed out"
                self.db.execute("INSERT INTO delivery VALUES (?, ?, ?)", (encounter_id, len(done) + 1, outcome))
            return self._get(session, encounter_id)


def partner_record(enc: dict) -> dict:
    return {"externalId": f"encounter-{enc['id']}", "priority": enc["urgency"], "reason": enc["chief_complaint"],
            "onsetDays": enc["symptom_days"], "allergyNote": enc["allergies"], "pharmacyName": enc.get("pharmacy") or "ask at visit"}
