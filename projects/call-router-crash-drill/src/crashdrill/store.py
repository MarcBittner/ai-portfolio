"""The shared queue. One SQLite file; every change is one short write transaction.

Times are seconds of the rush. A "try" is the number a router gets when it takes a caller. It only
grows, and a write that carries an older number is refused inside the same transaction as the write.
"""

import sqlite3
from collections import namedtuple
from contextlib import contextmanager

LEASE = 6.0  # seconds of the rush a router may hold a caller without an answer
OPEN = "('claimed','ringing','accepted','talking')"

Claim = namedtuple("Claim", "offer caller interp attempt lease_end")

SCHEMA = """
CREATE TABLE caller(id INTEGER PRIMARY KEY, lang TEXT NOT NULL, arrived REAL NOT NULL, state TEXT NOT NULL,
                    attempt INTEGER NOT NULL DEFAULT 0, hangup INTEGER NOT NULL DEFAULT 0);
CREATE INDEX caller_line ON caller(state, lang, arrived);
CREATE TABLE interp(id INTEGER PRIMARY KEY, on_duty INTEGER NOT NULL, idle_since REAL NOT NULL);
CREATE TABLE lang(interp INTEGER NOT NULL, lang TEXT NOT NULL);
CREATE TABLE offer(id INTEGER PRIMARY KEY, caller INTEGER NOT NULL, interp INTEGER NOT NULL, router TEXT NOT NULL,
                   attempt INTEGER NOT NULL, state TEXT NOT NULL, lease_end REAL NOT NULL, made_at REAL NOT NULL);
CREATE INDEX offer_state ON offer(state, lease_end);
CREATE INDEX offer_pair ON offer(caller, interp);
CREATE TABLE event(seq INTEGER PRIMARY KEY, t REAL NOT NULL, kind TEXT NOT NULL, who TEXT NOT NULL,
                   caller INTEGER, interp INTEGER, attempt INTEGER, note TEXT);
CREATE TABLE stat(router TEXT NOT NULL, t REAL NOT NULL, busy REAL NOT NULL, alive REAL NOT NULL);
"""
# The database itself refuses a second open offer or talk for an interpreter or for a caller.
GUARDS = f"""
CREATE UNIQUE INDEX one_open_per_interp ON offer(interp) WHERE state IN {OPEN};
CREATE UNIQUE INDEX one_open_per_caller ON offer(caller) WHERE state IN {OPEN};
"""


def create(path, interpreters, guards=True):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA + (GUARDS if guards else ""))
    db.execute("BEGIN")
    for p in interpreters:
        db.execute("INSERT INTO interp VALUES(?,1,?)", (p["id"], p["idle_since"]))
        db.executemany("INSERT INTO lang VALUES(?,?)", [(p["id"], lang) for lang in p["langs"]])
        db.execute("INSERT INTO event(t,kind,who,interp,note) VALUES(0,'interp_on','world',?,?)",
                   (p["id"], ",".join(p["langs"])))
    db.execute("COMMIT")
    db.close()


class Store:
    def __init__(self, path, clock, hook=lambda point: None):
        self.path, self.clock, self.hook = path, clock, hook
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.execute("PRAGMA synchronous=OFF")  # a throwaway file: a killed process loses nothing

    @contextmanager
    def write(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def log(self, kind, who, caller=None, interp=None, attempt=None, note=None, t=None):
        self.db.execute("INSERT INTO event(t,kind,who,caller,interp,attempt,note) VALUES(?,?,?,?,?,?,?)",
                        (self.clock() if t is None else t, kind, who, caller, interp, attempt, note))

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def events(self, after=0):
        names = ("seq", "t", "kind", "who", "caller", "interp", "attempt", "note")
        return [dict(zip(names, row, strict=True))
                for row in self.all("SELECT * FROM event WHERE seq>? ORDER BY seq", after)]

    def state_of(self, caller):
        return self.one("SELECT state FROM caller WHERE id=?", caller)[0]

    # ---- callers and interpreters ------------------------------------------------------------

    def arrive(self, caller, lang, arrived):
        with self.write() as db:
            db.execute("INSERT INTO caller(id,lang,arrived,state) VALUES(?,?,?,'waiting')", (caller, lang, arrived))
            self.log("arrived", "caller", caller, note=lang)

    def hang_up(self, caller):
        with self.write() as db:
            done = db.execute("UPDATE caller SET hangup=1 WHERE id=? AND hangup=0 AND state IN ('waiting','held')",
                              (caller,)).rowcount
            if done:
                self.log("hung_up", "caller", caller)
        return bool(done)

    def accept(self, offer, attempt):
        with self.write() as db:
            row = self.one("SELECT o.caller, o.interp, c.attempt, c.hangup FROM offer o JOIN caller c ON c.id=o.caller "
                           "WHERE o.id=? AND o.state='ringing'", offer)
            if not row or row[2] != attempt or row[3]:
                return False
            db.execute("UPDATE offer SET state='accepted' WHERE id=?", (offer,))
            self.log("accepted", "interpreter", row[0], row[1], attempt)
        return True

    def decline(self, offer, attempt):
        with self.write() as db:
            row = self.one("SELECT o.caller, o.interp FROM offer o JOIN caller c ON c.id=o.caller "
                           "WHERE o.id=? AND o.state='ringing' AND c.attempt=?", offer, attempt)
            if not row:
                return False
            self._release(db, offer, "declined", row[0], row[1])
            self.log("declined", "interpreter", row[0], row[1], attempt)
        return True

    def end_talk(self, offer):
        with self.write() as db:
            row = self.one("SELECT caller, interp FROM offer WHERE id=? AND state='talking'", offer)
            if not row:
                return False
            now = self.clock()
            db.execute("UPDATE offer SET state='ended' WHERE id=?", (offer,))
            db.execute("UPDATE caller SET state='done' WHERE id=?", (row[0],))
            db.execute("UPDATE interp SET idle_since=? WHERE id=?", (now, row[1]))
            self.log("talk_end", "world", row[0], row[1], t=now)
        return True

    def log_off(self, interp):
        with self.write() as db:
            db.execute("UPDATE interp SET on_duty=0 WHERE id=?", (interp,))
            self.log("interp_off", "interpreter", interp=interp)
            row = self.one("SELECT id, caller, attempt FROM offer WHERE interp=? AND state IN "
                           "('claimed','ringing','accepted')", interp)
            if row:
                self._release(db, row[0], "cancelled", row[1], interp)
                self.log("cancelled", "interpreter", row[1], interp, row[2])

    def _release(self, db, offer, state, caller, interp):
        db.execute("UPDATE offer SET state=? WHERE id=?", (state, offer))
        # The first arrival time stays, so the caller goes back to the same place in the line.
        db.execute("UPDATE caller SET state='waiting' WHERE id=? AND state='held'", (caller,))
        if state == "declined":
            db.execute("UPDATE interp SET idle_since=? WHERE id=?", (self.clock(), interp))

    # ---- what a router does ------------------------------------------------------------------

    def close_hang_ups(self, router):
        if not self.one("SELECT 1 FROM caller WHERE state IN ('waiting','held') AND hangup=1"):
            return 0
        with self.write() as db:
            rows = self.all("SELECT id FROM caller WHERE state IN ('waiting','held') AND hangup=1")
            for (caller,) in rows:
                offer = self.one(f"SELECT id, interp FROM offer WHERE caller=? AND state IN {OPEN}", caller)
                if offer:
                    db.execute("UPDATE offer SET state='cancelled' WHERE id=?", (offer[0],))
                db.execute("UPDATE caller SET state='gave_up' WHERE id=?", (caller,))
                self.log("gave_up", router, caller, offer[1] if offer else None)
            if rows:
                self.hook("during_hang_up")
        return len(rows)

    def expire(self, router):
        late = "SELECT id, caller, interp, attempt FROM offer WHERE state IN ('claimed','ringing') AND lease_end<=?"
        if not self.one(late, self.clock()):
            return 0
        with self.write() as db:
            rows = self.all(late, self.clock())
            for offer, caller, interp, attempt in rows:
                self._release(db, offer, "expired", caller, interp)
                self.log("expired", router, caller, interp, attempt)
        return len(rows)

    def claim(self, router):
        """The longest waiting caller for whom an interpreter is free, with the longest idle one."""
        pick = f"""
            SELECT c.id, i.id, c.attempt FROM interp i
            CROSS JOIN lang l ON l.interp=i.id
            CROSS JOIN caller c ON c.state='waiting' AND c.lang=l.lang AND c.hangup=0
            WHERE i.on_duty=1
              AND NOT EXISTS (SELECT 1 FROM offer o WHERE o.interp=i.id AND o.state IN {OPEN})
              AND NOT EXISTS (SELECT 1 FROM offer d WHERE d.caller=c.id AND d.interp=i.id AND d.state='declined')
            ORDER BY c.arrived, c.id, i.idle_since, i.id LIMIT 1"""
        if not self.one(pick):
            return None
        with self.write() as db:
            row = self.one(pick)
            if not row:
                return None
            caller, interp, attempt = row[0], row[1], row[2] + 1
            now = self.clock()
            lease_end = now + LEASE
            offer = db.execute("INSERT INTO offer(caller,interp,router,attempt,state,lease_end,made_at) "
                               "VALUES(?,?,?,?,'claimed',?,?)", (caller, interp, router, attempt, lease_end, now)
                               ).lastrowid
            db.execute("UPDATE caller SET state='held', attempt=? WHERE id=?", (attempt, caller))
            self.log("claimed", router, caller, interp, attempt, note=f"{lease_end:.3f}", t=now)
            self.hook("before_claim_written")
        return Claim(offer, caller, interp, attempt, lease_end)

    def _refuse(self, router, claim, what):
        newest, hangup = self.one("SELECT attempt, hangup FROM caller WHERE id=?", claim.caller)
        why = f"try {newest} is newer" if newest > claim.attempt else (
            "the caller hung up" if hangup else "the offer is closed")
        self.log("refused", router, claim.caller, claim.interp, claim.attempt, note=f"{what} refused, {why}")

    def ring(self, router, claim):
        """Start the interpreter's phone, only if this router's number is still the newest."""
        with self.write() as db:
            done = db.execute(
                "UPDATE offer SET state='ringing' WHERE id=? AND attempt=? AND router=? AND state='claimed' AND EXISTS"
                "(SELECT 1 FROM caller c WHERE c.id=offer.caller AND c.attempt=? AND c.hangup=0)",
                (claim.offer, claim.attempt, router, claim.attempt)).rowcount
            if done:
                self.log("rang", router, claim.caller, claim.interp, claim.attempt)
            else:
                self._refuse(router, claim, "ring")
        return bool(done)

    def accepted(self, router):
        return [Claim(*r) for r in self.all(
            "SELECT id, caller, interp, attempt, lease_end FROM offer WHERE state='accepted' AND router=?", router)]

    def connect(self, router, claim):
        with self.write() as db:
            done = db.execute(
                "UPDATE offer SET state='talking' WHERE id=? AND attempt=? AND router=? AND state='accepted' AND EXISTS"
                "(SELECT 1 FROM caller c WHERE c.id=offer.caller AND c.attempt=? AND c.hangup=0)",
                (claim.offer, claim.attempt, router, claim.attempt)).rowcount
            if done:
                db.execute("UPDATE caller SET state='talking' WHERE id=?", (claim.caller,))
                self.log("connected", router, claim.caller, claim.interp, claim.attempt)
            else:
                self._refuse(router, claim, "connect")
        return bool(done)

    def take_over(self, router):
        """An interpreter who accepted stays with the caller; only the router changes."""
        late = ("SELECT o.id, o.caller, o.interp, o.attempt FROM offer o JOIN caller c ON c.id=o.caller "
                "WHERE o.state='accepted' AND o.lease_end<=? AND c.hangup=0")
        if not self.one(late, self.clock()):
            return None
        with self.write() as db:
            now = self.clock()
            row = self.one(late, now)
            if not row:
                return None
            offer, caller, interp, attempt = row[0], row[1], row[2], row[3] + 1
            lease_end = now + LEASE
            db.execute("UPDATE offer SET router=?, attempt=?, lease_end=? WHERE id=?",
                       (router, attempt, lease_end, offer))
            db.execute("UPDATE caller SET attempt=? WHERE id=?", (attempt, caller))
            self.log("took_over", router, caller, interp, attempt, note=f"{lease_end:.3f}", t=now)
        return Claim(offer, caller, interp, attempt, lease_end)
