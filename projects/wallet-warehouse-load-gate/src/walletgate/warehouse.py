import random
import threading
from pathlib import Path

import duckdb

SQL_DIR = Path(__file__).parent / "sql"

FEEDS = {
    "cage": ("Casino cage", "SQL Server", ["Harbor Point Casino Resort", "Red Mesa Casino"]),
    "sportsbook": ("Sportsbook app", "MongoDB", ["Northline Sportsbook"]),
    "online": ("Online casino", "MongoDB", ["Northline Online Casino"]),
    "lottery": ("Lottery", "SQL Server", ["Prairie State Lottery"]),
    "racing": ("Horse racing", "Data lake files", ["Fairfield Downs"]),
}
ROWS = {"cage": 420, "sportsbook": 610, "online": 530, "lottery": 260, "racing": 180}

CHECKS = {
    "duplicates": {
        "title": "Every transaction is loaded once",
        "cause": "The casino cage re-sent its 02:00 batch after a timeout.",
        "fix": "Keep one row per transaction",
    },
    "missing": {
        "title": "Every source transaction arrived",
        "cause": "A sportsbook app release renamed a field and the extract skipped those documents.",
        "fix": "Re-extract the missing rows from source",
    },
    "amounts": {
        "title": "Amounts match the source",
        "cause": "One online casino shard sent dollars where the load expects cents, then converted them again.",
        "fix": "Restate amounts from source",
    },
    "players": {
        "title": "Every transaction has a known player",
        "cause": "Racing kiosk sign-ups had not reached the player table when the load ran.",
        "fix": "Hold those rows for review",
    },
}


def sql(name: str) -> str:
    return (SQL_DIR / f"{name}.sql").read_text()


def generate(seed: int = 7):
    rng = random.Random(seed)
    players = [f"P{n:06d}" for n in range(100001, 100481)]
    source = []
    for feed, (_, _, properties) in FEEDS.items():
        for i in range(ROWS[feed]):
            kind = rng.choices(["deposit", "play funding", "withdrawal"], [4, 5, 2])[0]
            source.append((
                f"{feed[:3].upper()}-{i + 1:05d}", feed, rng.choice(properties), rng.choice(players),
                kind, rng.randrange(1000, 60000, 500), rng.randrange(0, 1440),
            ))
    by_feed = {f: [r for r in source if r[1] == f] for f in FEEDS}

    new_players = {f"P{n:06d}" for n in range(900001, 900005)}
    for r, player in zip(rng.sample(by_feed["racing"], 4), sorted(new_players)):
        changed = r[:3] + (player,) + r[4:]
        source[source.index(r)] = changed

    landing = list(source)
    landing += rng.sample(by_feed["cage"], 14)
    skipped = {r[0] for r in rng.sample(by_feed["sportsbook"], 9)}
    landing = [r for r in landing if r[0] not in skipped]
    wrong = {r[0] for r in rng.sample(by_feed["online"], 6)}
    landing = [r[:5] + (r[5] * 100,) + r[6:] if r[0] in wrong else r for r in landing]
    return source, landing, players


class Warehouse:
    def __init__(self):
        self.lock = threading.Lock()
        self.con = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "128MB"})
        self.source, self.landing, self.players = generate()
        self.reset()

    def reset(self):
        with self.lock:
            c = self.con
            for t in ("source_txn", "landing_txn", "fact_wallet_txn", "quarantine_txn", "dim_player"):
                c.execute(f"DROP TABLE IF EXISTS {t}")
            c.execute(sql("schema"))
            self._insert("source_txn", self.source)
            self._insert("landing_txn", self.landing)
            c.executemany("INSERT INTO dim_player VALUES (?)", [(p,) for p in self.players])
            self.loaded = False
            self.history: list[str] = []

    def _insert(self, table, rows):
        cols = list(zip(*rows))
        self.con.execute(
            f"INSERT INTO {table} SELECT unnest(?), unnest(?), unnest(?), unnest(?), unnest(?), unnest(?), unnest(?)",
            [list(c) for c in cols],
        )

    def _rows(self, query: str):
        cur = self.con.execute(query)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def _count(self):
        return self.con.execute("SELECT count(*) FROM fact_wallet_txn").fetchone()[0]

    def load(self):
        with self.lock:
            before = self._count()
            if not self.loaded:
                self.con.execute(sql("load_append"))
                self.loaded = True
                note = f"First load appended {self._count():,} rows."
            else:
                self.con.execute(sql("load_keyed"))
                note = f"Re-run by transaction id added {self._count() - before} rows; {self._count():,} in the warehouse."
            self.history.append(note)

    def fix(self, check: str):
        with self.lock:
            if not self.loaded:
                raise ValueError("Run the load first.")
            found = len(self._rows(sql(f"check_{check}")))
            if not found:
                raise ValueError("That check already passes.")
            self.con.execute("BEGIN")
            try:
                self.con.execute(sql(f"fix_{check}"))
                self.con.execute("COMMIT")
            except Exception:
                self.con.execute("ROLLBACK")
                raise
            self.history.append(f"{CHECKS[check]['fix']}: {found} findings cleared.")

    def _failures(self):
        return [k for k in CHECKS if self._rows(sql(f"check_{k}"))]

    def state(self):
        with self.lock:
            checks = []
            for key, meta in CHECKS.items():
                rows = self._rows(sql(f"check_{key}")) if self.loaded else []
                status = "not run" if not self.loaded else ("fail" if rows else "pass")
                checks.append({
                    "key": key, **meta, "status": status, "count": len(rows), "rows": rows[:25],
                    "sql": sql(f"check_{key}"), "fix_sql": sql(f"fix_{key}"),
                })
            feeds = self._rows(sql("reconcile"))
            for f in feeds:
                f["name"], f["system"], _ = FEEDS[f["feed"]]
                f["row_gap"] = f["warehouse_rows"] + f["held_rows"] - f["source_rows"]
                f["cent_gap"] = f["warehouse_cents"] + f["held_cents"] - f["source_cents"]
            released = self.loaded and all(c["status"] == "pass" for c in checks)
            return {
                "loaded": self.loaded, "released": released, "feeds": feeds, "checks": checks,
                "history": self.history[-6:],
            }

    def report(self):
        with self.lock:
            released = self.loaded and not self._failures()
            held = self.con.execute("SELECT count(*), coalesce(sum(amount_cents), 0) FROM quarantine_txn").fetchone()
            return {
                "released": released,
                "rows": self._rows(sql("partner_report")) if released else [],
                "held_rows": held[0], "held_cents": int(held[1]), "sql": sql("partner_report"),
            }
