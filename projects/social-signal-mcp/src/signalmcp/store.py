"""In-memory SQLite post store: idempotent writes, dead letters, windowed reads."""

import sqlite3
import threading
from collections import deque
from datetime import UTC, datetime

from signalmcp import corpus
from signalmcp.ingest import Post, Reject, normalise

MAX_BATCH = 500
DEAD_LETTERS = 50


class Store:
    def __init__(self) -> None:
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._db.executescript("""
            CREATE TABLE posts(id TEXT PRIMARY KEY, platform TEXT, author TEXT, ts INTEGER,
              text TEXT, brand TEXT, sentiment REAL, tags TEXT, content_hash TEXT UNIQUE);
            CREATE INDEX posts_brand_ts ON posts(brand, ts);
        """)
        self.dead: deque[dict] = deque(maxlen=DEAD_LETTERS)
        self.totals = {"accepted": 0, "duplicate": 0, "rejected": 0}

    def ingest(self, platform: str, records: list[dict]) -> dict:
        if len(records) > MAX_BATCH:
            raise ValueError(f"batch of {len(records)} exceeds the {MAX_BATCH} record cap")
        counts = {"accepted": 0, "duplicate": 0, "rejected": 0}
        reasons: dict[str, int] = {}
        with self._lock:
            for raw in records:
                try:
                    post = normalise(platform, raw)
                except Reject as exc:
                    counts["rejected"] += 1
                    reasons[str(exc)] = reasons.get(str(exc), 0) + 1
                    self.dead.append({"platform": platform, "reason": str(exc),
                                      "record": str(raw)[:120]})
                    continue
                if self._insert(post):
                    counts["accepted"] += 1
                else:
                    counts["duplicate"] += 1
            for k, v in counts.items():
                self.totals[k] += v
        return {**counts, "reasons": reasons}

    def _insert(self, p: Post) -> bool:
        cur = self._db.execute(
            "INSERT OR IGNORE INTO posts VALUES (?,?,?,?,?,?,?,?,?)",
            (p.id, p.platform, p.author, p.ts, p.text, p.brand, p.sentiment,
             ",".join(p.tags), p.content_hash))
        return cur.rowcount == 1

    def ingest_mixed(self, rows: list[tuple[str, dict]]) -> dict:
        total = {"accepted": 0, "duplicate": 0, "rejected": 0}
        reasons: dict[str, int] = {}
        for platform in dict.fromkeys(p for p, _ in rows):
            res = self.ingest(platform, [r for p, r in rows if p == platform])
            for k in total:
                total[k] += res[k]
            for why, n in res["reasons"].items():
                reasons[why] = reasons.get(why, 0) + n
        return {**total, "reasons": reasons}

    def query(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    def as_of(self) -> datetime:
        row = self.query("SELECT MAX(ts) m FROM posts")[0]
        return datetime.fromtimestamp(row["m"] or 0, UTC)

    def stats(self) -> dict:
        by = {r["platform"]: r["n"] for r in self.query(
            "SELECT platform, COUNT(*) n FROM posts GROUP BY platform")}
        return {"posts": sum(by.values()), "by_platform": by, "totals": dict(self.totals),
                "dead_letters": len(self.dead), "as_of": self.as_of().isoformat()}


def seeded() -> Store:
    store = Store()
    store.ingest_mixed(corpus.history())
    store.totals = {"accepted": 0, "duplicate": 0, "rejected": 0}
    store.dead.clear()
    return store
