import sqlite3
import threading
from pathlib import Path

from . import sample
from .names import name_key

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()

CHECKS = [
    ("matched", "Every vote belongs to a known officeholder", """
SELECT MIN(id) AS id, district, raw_name FROM vote_rows
WHERE officeholder_id IS NULL AND dropped = 0
GROUP BY district, raw_name ORDER BY district, raw_name"""),
    ("term", "Every vote was cast during the person's term", """
SELECT v.id, v.bill, v.district, o.name, v.vote_date, o.term_end FROM vote_rows v
JOIN officeholders o ON o.id = v.officeholder_id
WHERE v.dropped = 0 AND v.vote_date NOT BETWEEN o.term_start AND o.term_end"""),
    ("agree", "The two feeds record the same vote", """
SELECT v.bill, o.id AS officeholder_id, o.name, o.district,
       MAX(CASE WHEN v.source = 'A' THEN v.vote END) AS feed_a,
       MAX(CASE WHEN v.source = 'B' THEN v.vote END) AS feed_b
FROM vote_rows v JOIN officeholders o ON o.id = v.officeholder_id
LEFT JOIN rulings r ON r.bill = v.bill AND r.officeholder_id = o.id
WHERE v.dropped = 0 AND r.vote IS NULL
GROUP BY v.bill, o.id HAVING COUNT(DISTINCT v.vote) > 1"""),
    ("totals", "Counted votes equal the official totals", """
SELECT t.bill, t.yes AS official_yes, t.no AS official_no,
       COALESCE(SUM(v.vote = 'yes'), 0) AS counted_yes, COALESCE(SUM(v.vote = 'no'), 0) AS counted_no
FROM totals t LEFT JOIN votes v ON v.bill = t.bill
GROUP BY t.bill HAVING counted_yes <> official_yes OR counted_no <> official_no ORDER BY t.bill"""),
    ("winners", "Every election winner has an officeholder record", """
SELECT district, candidate, ballots FROM winners WHERE officeholder_id IS NULL ORDER BY district"""),
]


class Conflict(Exception):
    pass


class Store:
    def __init__(self, path: str = ":memory:"):
        self.path = path
        self.lock = threading.RLock()
        self.db = None
        self.reset()

    def reset(self):
        with self.lock:
            if self.db:
                self.db.close()
            if self.path != ":memory:":
                Path(self.path).unlink(missing_ok=True)
            self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
            self.db.row_factory = sqlite3.Row
            self.db.executescript(SCHEMA)
            self.db.executemany("INSERT INTO officeholders VALUES (?,?,?,?,?,?)", sample.OFFICEHOLDERS)
            self.loads = 0
            self.last_load = None
            self.published = False

    def rows(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def _match(self):
        known = {(o["district"], name_key(o["name"])): o["id"] for o in self.rows("SELECT * FROM officeholders")}
        for a in self.rows("SELECT * FROM aliases"):
            known[(a["district"], a["name_key"])] = a["officeholder_id"]
        for table, column in (("vote_rows", "raw_name"), ("results", "candidate")):
            for row in self.rows(f"SELECT rowid AS rid, district, {column} AS n FROM {table} "
                                 "WHERE officeholder_id IS NULL"):
                found = known.get((row["district"], name_key(row["n"])))
                if found:
                    self.db.execute(f"UPDATE {table} SET officeholder_id = ? WHERE rowid = ?", (found, row["rid"]))

    def load(self):
        """First call loads both feeds and county results; later calls add the next roll call. Safe to repeat."""
        with self.lock:
            if self.loads == 0:
                feed_a, feed_b = sample.first_batch()
                bills, results = sample.BILLS, sample.precinct_results()
            else:
                bill, feed_a = sample.next_batch()
                bills, feed_b, results = [bill], [], []
            read = new = 0
            for bill in bills:
                self.db.execute("INSERT OR IGNORE INTO totals VALUES (?,?,?,?,?)", bill)
            flat = [("A", r["bill_number"], r["date"], v["district"], v["name"],
                     "yes" if v["vote_text"] == "Yea" else "no") for r in feed_a for v in r["votes"]]
            flat += [("B", r["identifier"][:2] + " " + r["identifier"][2:], e["start_date"], v["district"],
                      v["voter_name"], v["option"]) for r in feed_b for e in r["vote_events"] for v in e["votes"]]
            for row in flat:
                read += 1
                new += self.db.execute(
                    "INSERT OR IGNORE INTO vote_rows (source, bill, vote_date, district, raw_name, vote) "
                    "VALUES (?,?,?,?,?,?)", row).rowcount
            for row in results:
                self.db.execute("INSERT OR IGNORE INTO results (district, precinct, candidate, ballots) "
                                "VALUES (?,?,?,?)", row)
            self._match()
            self.loads += 1
            self.published = False
            self.last_load = {"vote_rows_read": read, "new_rows": new, "precinct_rows": len(results)}

    def link(self, row_id: int, officeholder_id: int):
        with self.lock:
            row = self.db.execute("SELECT * FROM vote_rows WHERE id = ? AND officeholder_id IS NULL",
                                  (row_id,)).fetchone()
            person = self.db.execute("SELECT * FROM officeholders WHERE id = ?", (officeholder_id,)).fetchone()
            if not row or not person or person["district"] != row["district"]:
                raise Conflict("That name is already linked, or the person holds a different district.")
            self.db.execute("INSERT OR REPLACE INTO aliases VALUES (?,?,?)",
                            (row["district"], name_key(row["raw_name"]), officeholder_id))
            self._match()

    def drop(self, row_id: int):
        with self.lock:
            if row_id not in [r["id"] for r in self.rows(CHECKS[1][2])]:
                raise Conflict("Only a vote dated outside the person's term can be dropped.")
            self.db.execute("UPDATE vote_rows SET dropped = 1 WHERE id = ?", (row_id,))

    def rule(self, bill: str, officeholder_id: int, vote: str):
        with self.lock:
            open_ = [(r["bill"], r["officeholder_id"]) for r in self.rows(CHECKS[2][2])]
            if (bill, officeholder_id) not in open_:
                raise Conflict("The feeds do not disagree on that vote.")
            self.db.execute("INSERT INTO rulings VALUES (?,?,?)", (bill, officeholder_id, vote))

    def add_winner(self, district: str):
        with self.lock:
            winner = self.db.execute("SELECT * FROM winners WHERE district = ? AND officeholder_id IS NULL",
                                     (district,)).fetchone()
            if not winner:
                raise Conflict("That district has no winner waiting for a record.")
            self.db.execute("INSERT INTO officeholders (name, office, district, term_start, term_end) "
                            "VALUES (?, 'State House (elect)', ?, '2027-01-04', '2029-01-01')",
                            (winner["candidate"].title(), district))
            self._match()

    def publish(self):
        with self.lock:
            if not self.loads or any(c["failing"] for c in self.checks()):
                raise Conflict("Publish is blocked until every check passes.")
            self.published = True

    def checks(self):
        out = []
        for key, title, sql in CHECKS:
            failing = self.rows(sql) if self.loads else []
            out.append({"key": key, "title": title, "sql": sql.strip(), "failing": failing})
        return out

    def state(self):
        with self.lock:
            table, limits = [], []
            if self.published:
                bills = self.rows("SELECT * FROM totals ORDER BY vote_date")
                votes = {(v["officeholder_id"], v["bill"]): v["vote"] for v in self.rows("SELECT * FROM votes")}
                for o in self.rows("SELECT * FROM officeholders WHERE term_start < '2027-01-01' "
                                   "ORDER BY district, term_start"):
                    cast = {b["bill"]: votes.get((o["id"], b["bill"])) for b in bills}
                    table.append({"name": o["name"], "district": o["district"], "votes": cast,
                                  "record": f"{sum(v == 'yes' for v in cast.values())} of "
                                            f"{sum(v is not None for v in cast.values())}"})
                    if any(v is None for v in cast.values()):
                        limits.append(f"{o['name']} ({o['district']}) did not hold the seat for every vote. "
                                      "A blank is not a no.")
                dropped = self.rows("SELECT COUNT(*) AS n FROM vote_rows WHERE dropped = 1")[0]["n"]
                if dropped:
                    limits.append(f"{dropped} vote row left out: dated after the person's term ended.")
                ruled = self.rows("SELECT COUNT(*) AS n FROM rulings")[0]["n"]
                if ruled:
                    limits.append(f"{ruled} vote settled by a person where the two feeds disagreed.")
            return {
                "loads": self.loads,
                "last_load": self.last_load,
                "published": self.published,
                "bills": self.rows("SELECT * FROM totals ORDER BY vote_date"),
                "officeholders": self.rows("SELECT id, name, district, term_end FROM officeholders "
                                           "ORDER BY district, term_start"),
                "checks": self.checks(),
                "table": table,
                "limits": limits,
            }
