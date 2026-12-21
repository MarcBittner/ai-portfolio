from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from .stream import BASE_TS, DAY, LATE_AFTER, PARTITIONS, Stream

BATCH = 50
REQUIRED = ("event_id", "account", "kind", "ts", "units")


def check(ev: dict, watermark: int) -> str | None:
    for k in REQUIRED:
        if k not in ev:
            return f"missing_{k}"
    if not isinstance(ev["units"], int) or isinstance(ev["units"], bool) or ev["units"] < 0:
        return "bad_units"
    if ev["ts"] < watermark - LATE_AFTER:
        return "late_beyond_window"
    return None


def day_of(ts: int) -> str:
    d = (ts - BASE_TS) // DAY
    return f"2026-01-{d + 1:02d}" if 0 <= d < 31 else f"day+{d}"


def new_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE silver (event_id TEXT PRIMARY KEY, account TEXT, kind TEXT, ts INT, units INT, day TEXT, part INT)")
    db.execute("CREATE TABLE quarantine (event_id TEXT, part INT, off INT, reason TEXT)")
    return db


@dataclass
class Pipeline:
    stream: Stream
    workers: int = 3
    committed: list[int] = field(default_factory=lambda: [0] * PARTITIONS)
    watermark: int = 0
    db: sqlite3.Connection = field(default_factory=new_db)
    bronze: int = 0
    dupes: int = 0
    replayed: int = 0
    rebalances: int = 0
    dead: set[int] = field(default_factory=set)
    log: list[str] = field(default_factory=list)
    max_pos: list[int] = field(default_factory=lambda: [0] * PARTITIONS)

    def assignment(self) -> dict[int, list[int]]:
        live = [w for w in range(self.workers) if w not in self.dead]
        out: dict[int, list[int]] = {w: [] for w in range(self.workers)}
        for p in range(PARTITIONS):
            if live:
                out[live[p % len(live)]].append(p)
        return out

    def set_workers(self, n: int) -> None:
        self.workers = max(1, min(6, n))
        self.dead = {d for d in self.dead if d < self.workers}
        self.rebalances += 1
        self.log.append(f"rebalance: {self.workers} workers, {len(self.dead)} down")

    def crash(self, w: int) -> None:
        if w not in range(self.workers) or w in self.dead:
            return
        for p in self.assignment()[w]:
            self._process(p, crash_after_write=True)
        self.dead.add(w)
        self.rebalances += 1
        self.log.append(f"worker {w} crashed after writing a batch, before committing its offset: the new owner reads it again")

    def revive(self, w: int) -> None:
        if w in self.dead:
            self.dead.discard(w)
            self.rebalances += 1
            self.log.append(f"worker {w} back: partitions rebalanced")

    def _process(self, p: int, crash_after_write: bool = False) -> int:
        rows = self.stream.partitions[p]
        start = self.committed[p]
        batch = rows[start:start + BATCH]
        for i, ev in enumerate(batch):
            off = start + i
            if off < self.max_pos[p]:
                self.replayed += 1
            self.bronze += 1
            ts = ev.get("ts")
            if isinstance(ts, int):
                self.watermark = max(self.watermark, ts)
            why = check(ev, self.watermark)
            if why:
                self.db.execute("INSERT INTO quarantine VALUES (?,?,?,?)", (ev.get("event_id"), p, off, why))
                continue
            cur = self.db.execute(
                "INSERT OR IGNORE INTO silver VALUES (?,?,?,?,?,?,?)",
                (ev["event_id"], ev["account"], ev["kind"], ev["ts"], ev["units"], day_of(ev["ts"]), p),
            )
            if cur.rowcount == 0:
                self.dupes += 1
        self.max_pos[p] = max(self.max_pos[p], start + len(batch))
        if not crash_after_write:
            self.committed[p] = start + len(batch)
        return len(batch)

    def step(self, rounds: int = 1) -> int:
        done = 0
        for _ in range(rounds):
            for owner, parts in self.assignment().items():
                if owner in self.dead:
                    continue
                for p in parts:
                    done += self._process(p)
        return done

    def lag(self) -> list[int]:
        return [e - c for e, c in zip(self.stream.end_offsets(), self.committed, strict=True)]

    def state(self) -> dict:
        q = dict(self.db.execute("SELECT reason, COUNT(*) FROM quarantine GROUP BY reason").fetchall())
        silver = self.db.execute("SELECT COUNT(*) FROM silver").fetchone()[0]
        lag = self.lag()
        return {
            "workers": self.workers,
            "dead": sorted(self.dead),
            "assignment": {str(k): v for k, v in self.assignment().items()},
            "end": self.stream.end_offsets(),
            "committed": self.committed,
            "lag": lag,
            "total_lag": sum(lag),
            "lag_slo": 300,
            "lag_ok": sum(lag) <= 300,
            "bronze_reads": self.bronze,
            "silver": silver,
            "duplicates_dropped": self.dupes,
            "replayed_after_crash": self.replayed,
            "quarantine": q,
            "rebalances": self.rebalances,
            "log": self.log[-8:],
        }
