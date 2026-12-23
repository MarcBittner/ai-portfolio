"""Fleet records in SQL: daily results per agent, and a hash-chained audit trail."""
import hashlib
import os
import sqlite3
import threading

LOCK = threading.Lock()
DB = os.environ.get("OPSAGENTS_DB", ":memory:")

SCHEMA = """
CREATE TABLE IF NOT EXISTS agent(id TEXT PRIMARY KEY, name TEXT, budget REAL, writes INTEGER, version INTEGER);
CREATE TABLE IF NOT EXISTS daily(agent_id TEXT, age INTEGER, runs INTEGER, passed INTEGER, cost REAL);
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, what TEXT, prev TEXT, hash TEXT);
"""

# (id, name, daily budget $, pass rate last week, pass rate this week, cost per day $)
SEED = [
    ("triage", "Well pad triage", 6.0, .96, .97, 3.1),
    ("owner", "Royalty owner inquiries", 5.0, .95, .81, 3.8),
    ("intake", "Work order intake", 4.0, .93, .94, 6.2),
    ("nom", "Gas nomination variance", 3.0, .98, .98, 1.4),
]

SUMMARY = """
SELECT a.id, a.name, a.budget, a.writes, a.version,
       SUM(CASE WHEN d.age < 7 THEN d.runs ELSE 0 END) AS runs,
       1.0 * SUM(CASE WHEN d.age < 7 THEN d.passed ELSE 0 END) / SUM(CASE WHEN d.age < 7 THEN d.runs ELSE 0 END) AS now,
       1.0 * SUM(CASE WHEN d.age >= 7 THEN d.passed ELSE 0 END) / SUM(CASE WHEN d.age >= 7 THEN d.runs ELSE 0 END) AS before,
       SUM(CASE WHEN d.age < 7 THEN d.cost ELSE 0 END) / 7 AS cost
FROM agent a JOIN daily d ON d.agent_id = a.id GROUP BY a.id ORDER BY a.rowid
"""


class Fleet:
    def __init__(self, path: str = DB):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.reset()

    def reset(self):
        with LOCK:
            self.db.executescript("DROP TABLE IF EXISTS agent; DROP TABLE IF EXISTS daily; DROP TABLE IF EXISTS audit;")
            self.db.executescript(SCHEMA)
            for agent_id, name, budget, before, now, cost in SEED:
                self.db.execute("INSERT INTO agent VALUES (?,?,?,1,1)", (agent_id, name, budget))
                for age in range(14):
                    runs = 100
                    rate = now if age < 7 else before
                    self.db.execute("INSERT INTO daily VALUES (?,?,?,?,?)",
                                    (agent_id, age, runs, round(runs * rate), cost))
            self.db.commit()
        self.log("Sample fleet loaded")

    def log(self, what: str):
        with LOCK:
            last = self.db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            prev = last["hash"] if last else "0" * 16
            digest = hashlib.sha256(f"{prev}|{what}".encode()).hexdigest()[:16]
            self.db.execute("INSERT INTO audit(what, prev, hash) VALUES (?,?,?)", (what, prev, digest))
            self.db.commit()

    def agents(self) -> list[dict]:
        with LOCK:
            rows = [dict(r) for r in self.db.execute(SUMMARY)]
        for r in rows:
            r["alerts"] = []
            if r["before"] - r["now"] >= .05:
                r["alerts"].append(f"Drifting: pass rate fell {round((r['before'] - r['now']) * 100)} points")
            if r["cost"] > r["budget"]:
                r["alerts"].append(f"Over budget: ${r['cost']:.2f} a day against ${r['budget']:.2f}")
        return rows

    def narrow(self, agent_id: str) -> bool:
        with LOCK:
            done = self.db.execute("UPDATE agent SET writes = 0 WHERE id = ? AND writes = 1", (agent_id,)).rowcount
            self.db.commit()
        if done:
            self.log(f"Write tools removed from agent '{agent_id}'; it can now only read")
        return bool(done)

    def deploy(self, agent_id: str, writes: bool, summary: str) -> int:
        with LOCK:
            self.db.execute("UPDATE agent SET version = version + 1, writes = ? WHERE id = ?", (int(writes), agent_id))
            self.db.commit()
            version = self.db.execute("SELECT version FROM agent WHERE id = ?", (agent_id,)).fetchone()["version"]
        self.log(f"Deployed '{agent_id}' version {version}: {summary}")
        return version

    def audit(self) -> dict:
        with LOCK:
            rows = [dict(r) for r in self.db.execute("SELECT seq, what, prev, hash FROM audit ORDER BY seq")]
        prev, intact = "0" * 16, True
        for r in rows:
            intact &= r["prev"] == prev and r["hash"] == hashlib.sha256(f"{prev}|{r['what']}".encode()).hexdigest()[:16]
            prev = r["hash"]
        return {"intact": intact, "entries": rows[-12:][::-1]}
