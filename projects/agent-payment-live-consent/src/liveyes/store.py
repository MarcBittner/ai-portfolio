"""One throwaway SQLite file: typed words while a session runs, its answers, and each visitor's record."""
import hashlib
import json
import secrets
import sqlite3
from pathlib import Path

from . import record

VISITORS_KEPT = 500
LINES_KEPT = 60

SEEDS = [
    ("Your travel agent", 8900, "Larkspur Rail", "approved"),
    ("Your bill agent", 6420, "Alder Water Board", "approved"),
    ("Your shopping agent", 31500, "Juniper Home Goods", "refused"),
]


class Full(Exception):
    pass


def encode(line: dict) -> bytes:
    return json.dumps(line, sort_keys=True, separators=(",", ":")).encode()


class Store:
    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "sessions.db"
        self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        # Deleted rows are overwritten, and no journal file keeps a second copy.
        for pragma in ("secure_delete=ON", "journal_mode=MEMORY", "synchronous=OFF"):
            self.db.execute(f"PRAGMA {pragma}")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS typed (session TEXT PRIMARY KEY, words TEXT, salt BLOB);
            CREATE TABLE IF NOT EXISTS answers (session TEXT PRIMARY KEY, state TEXT);
            CREATE TABLE IF NOT EXISTS lines (visitor TEXT, n INTEGER, leaf BLOB, PRIMARY KEY (visitor, n));
            CREATE TABLE IF NOT EXISTS visitors (visitor TEXT PRIMARY KEY, seen INTEGER);
        """)
        self._clock = 0

    def clear(self):
        for table in ("typed", "answers", "lines", "visitors"):
            self.db.execute(f"DELETE FROM {table}")

    def add_typed(self, session: str, words: str):
        self.db.execute("INSERT INTO typed VALUES (?, ?, ?)", (session, words, secrets.token_bytes(32)))

    def save_state(self, session: str, state: dict):
        self.db.execute("INSERT OR REPLACE INTO answers VALUES (?, ?)", (session, json.dumps(state)))

    def typed_hash(self, session: str) -> str:
        words, salt = self.db.execute("SELECT words, salt FROM typed WHERE session = ?", (session,)).fetchone()
        return hashlib.sha256(salt + words.encode()).hexdigest()

    def forget(self, session: str):
        """The words and the salt of their hash go together, so the hash left in the record cannot be guessed back."""
        self.db.execute("DELETE FROM typed WHERE session = ?", (session,))
        self.db.execute("DELETE FROM answers WHERE session = ?", (session,))

    def typed_rows(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM typed").fetchone()[0]

    def leaves(self, visitor: str) -> list[bytes]:
        self._clock += 1
        known = self.db.execute("SELECT 1 FROM visitors WHERE visitor = ?", (visitor,)).fetchone()
        self.db.execute("INSERT OR REPLACE INTO visitors VALUES (?, ?)", (visitor, self._clock))
        if not known:
            self._seed(visitor)
            old = "SELECT visitor FROM visitors ORDER BY seen DESC LIMIT -1 OFFSET ?"
            self.db.execute(f"DELETE FROM lines WHERE visitor IN ({old})", (VISITORS_KEPT,))
            self.db.execute(f"DELETE FROM visitors WHERE visitor IN ({old})", (VISITORS_KEPT,))
        rows = self.db.execute("SELECT leaf FROM lines WHERE visitor = ? ORDER BY n", (visitor,))
        return [r[0] for r in rows]

    def _seed(self, visitor: str):
        for n, (agent, cents, payee, verdict) in enumerate(SEEDS, 1):
            line = {"line": n, "agent": agent, "amount": f"{cents / 100:,.2f}", "payee": payee, "verdict": verdict,
                    "typed_hash": hashlib.sha256(f"made-up older session {n}".encode()).hexdigest()}
            self.db.execute("INSERT OR REPLACE INTO lines VALUES (?, ?, ?)", (visitor, n, encode(line)))

    def append(self, visitor: str, line: dict) -> dict:
        """Adds a line and proves it: it is in the new head, and the older head is still its beginning."""
        entries = self.leaves(visitor)
        if len(entries) >= LINES_KEPT:
            raise Full
        old = len(entries)
        entries.append(encode({"line": old + 1} | line))
        self.db.execute("INSERT INTO lines VALUES (?, ?, ?)", (visitor, old + 1, entries[-1]))
        head, old_head = record.root(entries), record.root(entries[:old])
        return {
            "line": old + 1, "size": old + 1, "head": head.hex(), "old_size": old, "old_head": old_head.hex(),
            "included": record.verify_inclusion(entries[-1], old, old + 1, record.inclusion_proof(old, entries), head),
            "grows_only": record.verify_consistency(old, old + 1, old_head, head,
                                                    record.consistency_proof(old, entries)),
        }

    def reset(self, visitor: str):
        self.db.execute("DELETE FROM lines WHERE visitor = ?", (visitor,))
        self.db.execute("DELETE FROM visitors WHERE visitor = ?", (visitor,))

    def view(self, visitor: str) -> dict:
        entries = self.leaves(visitor)
        return {"lines": [json.loads(e) for e in entries], "size": len(entries), "head": record.root(entries).hex()}

    def tamper(self, visitor: str, number: int, amount: str) -> dict:
        """Changes an old line in a copy and runs both proofs against the heads that were saved before."""
        entries = self.leaves(visitor)
        size, saved = len(entries), len(entries) - 1
        head, saved_head = record.root(entries), record.root(entries[:saved])
        copy = list(entries)
        line = json.loads(copy[number - 1])
        was, line["amount"] = line["amount"], amount
        copy[number - 1] = encode(line)
        index = number - 1
        return {
            "line": number, "was": was, "now": amount, "size": size, "saved_size": saved,
            "head": head.hex(), "copy_head": record.root(copy).hex(),
            "included": record.verify_inclusion(copy[index], index, size, record.inclusion_proof(index, copy), head),
            # Is the record saved earlier still the beginning of the copy? Asked of the copy's own head.
            "grows_only": record.verify_consistency(saved, size, saved_head, record.root(copy),
                                                    record.consistency_proof(saved, copy)),
        }
