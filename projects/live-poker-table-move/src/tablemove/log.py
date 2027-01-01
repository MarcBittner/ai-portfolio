"""The log of hands in SQLite. An action counts only once it is a row here."""

import json
import sqlite3

SCHEMA = """
CREATE TABLE tables (tbl INTEGER PRIMARY KEY, owner_no INTEGER NOT NULL, server TEXT NOT NULL);
CREATE TABLE log (
  seq INTEGER PRIMARY KEY, tbl INTEGER NOT NULL, owner_no INTEGER NOT NULL,
  hand_no INTEGER NOT NULL, kind TEXT NOT NULL, t REAL NOT NULL, click_id TEXT UNIQUE, data TEXT NOT NULL);
CREATE INDEX log_tbl ON log (tbl, kind, seq);
-- Kept apart from the log: the cards not yet dealt are never part of anything the page is given.
CREATE TABLE decks (tbl INTEGER, hand_no INTEGER, cards TEXT NOT NULL, PRIMARY KEY (tbl, hand_no));
CREATE TRIGGER only_the_owner_writes BEFORE INSERT ON log
WHEN NEW.owner_no IS NOT (SELECT owner_no FROM tables WHERE tbl = NEW.tbl)
BEGIN SELECT RAISE(ABORT, 'stale owner'); END;
"""

COLUMNS = ("seq", "tbl", "owner_no", "hand_no", "kind", "t", "click_id", "data")


class StaleOwner(Exception):
    pass


class DuplicateClick(Exception):
    pass


class Log:
    def __init__(self, path=":memory:"):
        # Autocommit: each row is its own transaction, and the trigger checks the owner inside it.
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.execute("PRAGMA synchronous=OFF")
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'log'").fetchone():
            self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def open_table(self, tbl, server):
        self.db.execute("INSERT INTO tables VALUES (?, 1, ?)", (tbl, server))
        return 1

    def owner(self, tbl):
        return self.db.execute("SELECT owner_no, server FROM tables WHERE tbl = ?", (tbl,)).fetchone()

    def take(self, tbl, server, t):
        """Give the table to a server under a new, higher owner number."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute("UPDATE tables SET owner_no = owner_no + 1, server = ? WHERE tbl = ?", (server, tbl))
            owner_no = self.owner(tbl)[0]
            self.append(tbl, owner_no, 0, "owner", t, {"server": server})
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return owner_no

    def append(self, tbl, owner_no, hand_no, kind, t, data, click_id=None):
        try:
            self.db.execute(
                "INSERT INTO log(tbl, owner_no, hand_no, kind, t, click_id, data) VALUES (?,?,?,?,?,?,?)",
                (tbl, owner_no, hand_no, kind, t, click_id, json.dumps(data, separators=(",", ":"))),
            )
        except sqlite3.IntegrityError as error:
            if "stale owner" in str(error):
                raise StaleOwner(f"table {tbl} has a newer owner") from error
            if "click_id" in str(error):
                raise DuplicateClick(click_id) from error
            raise

    def has_click(self, click_id):
        return self.db.execute("SELECT 1 FROM log WHERE click_id = ?", (click_id,)).fetchone() is not None

    def put_deck(self, tbl, hand_no, deck):
        self.db.execute("INSERT INTO decks VALUES (?, ?, ?)", (tbl, hand_no, "".join(deck)))

    def deck(self, tbl, hand_no):
        cards = self.db.execute("SELECT cards FROM decks WHERE tbl = ? AND hand_no = ?", (tbl, hand_no)).fetchone()[0]
        return [cards[i : i + 2] for i in range(0, len(cards), 2)]

    def records(self, tbl=None, since_seq=0):
        where, args = "WHERE seq > ?", [since_seq]
        if tbl is not None:
            where, args = where + " AND tbl = ?", args + [tbl]
        for row in self.db.execute(f"SELECT {', '.join(COLUMNS)} FROM log {where} ORDER BY seq", args):
            record = dict(zip(COLUMNS, row))
            record["data"] = json.loads(record["data"])
            yield record

    def last_seq(self, tbl, kind):
        return self.db.execute("SELECT MAX(seq) FROM log WHERE tbl = ? AND kind = ?", (tbl, kind)).fetchone()[0] or 0
