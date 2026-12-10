"""Fetch, snapshot, extract, check, load. A batch that fails a check is held, never half loaded."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta

from . import sources as S

SCHEMA = """
create table snapshots(id integer primary key, source text, cycle int, fetched_at text, sha text, pages text,
  expected int, status text, extractor int);
create table records(source text, key text, title text, place text, observed text, value int, hash text,
  snapshot_id int, extractor int, loaded_at text, primary key (source, key));
create table runs(source text, snapshot_id int, new int, updated int, duplicate int, via text);
"""
ATTEMPTS = 3


class Extractor(dict):
    """{"version", "map": {field: column}, "dates": "iso"|"dmy", "scale": 1|1000}"""


def first_extractor(src: S.Source) -> Extractor:
    return Extractor(version=1, map=dict(src.names), dates="iso", scale=1)


def extract(source_id: str, pages: list[str], spec: dict) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for body in pages:
        for raw in S.parse(source_id, body):
            try:
                r = {f: str(raw[spec["map"][f]]).strip() for f in S.FIELDS}
                fmt = "%Y-%m-%d" if spec["dates"] == "iso" else "%d/%m/%Y"
                r["observed"] = datetime.strptime(r["observed"], fmt).strftime("%Y-%m-%d")
                r["value"] = int(r["value"]) * spec["scale"]
                rows.append(r)
            except KeyError as e:
                errors.append(f"column {e.args[0]!r} not found")
            except ValueError as e:
                errors.append(str(e)[:80])
    return rows, errors


def row_hash(r: dict) -> str:
    return hashlib.sha256("|".join(str(r[f]) for f in S.FIELDS).encode()).hexdigest()[:12]


class Collector:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.cycle = -1
        self.faults: dict[str, set[str]] = {i: set() for i in S.SOURCES}
        self.extractors = {i: [first_extractor(s)] for i, s in S.SOURCES.items()}
        self.last: dict[str, dict] = {}
        self.log: list[str] = []
        self.naive_wrong: dict[str, int] = {i: 0 for i in S.SOURCES}
        self.run_cycle()

    def now(self) -> datetime:
        return S.EPOCH + self.cycle * S.CYCLE

    def active(self, sid: str) -> Extractor:
        return self.extractors[sid][-1]

    def note(self, text: str):
        self.log.insert(0, f"{self.now():%d %b %H:%M}  {text}")
        del self.log[60:]

    def fetch(self, sid: str) -> dict:
        """Returns pages plus a trail of every attempt. Retries what retrying can fix."""
        src, faults = S.SOURCES[sid], self.faults[sid]
        truth = S.published(src, self.cycle)
        trail, pages = [], []
        if "captcha" in faults:
            return {"pages": [], "expected": len(truth), "blocked": True,
                    "trail": ["GET page 1: 403 login wall with CAPTCHA. Not retried and not bypassed."]}
        chunks = [truth[i:i + S.PAGE] for i in range(0, len(truth), S.PAGE)]
        token_fresh = "auth" not in faults
        limited = "rate_limit" in faults
        for n, chunk in enumerate(chunks, 1):
            for attempt in range(1, ATTEMPTS + 1):
                if not token_fresh:
                    trail.append(f"GET page {n}: 401 token expired. Refreshed the token, retrying.")
                    token_fresh = True
                    continue
                if limited:
                    trail.append(f"GET page {n}: 429, Retry-After 900s. Waited, retrying.")
                    limited = False
                    continue
                if "partial" in faults and n == 2:
                    wait = 2 ** attempt
                    trail.append(f"GET page {n}: 503, attempt {attempt} of {ATTEMPTS}, backing off {wait}s.")
                    continue
                pages.append(S.render(src, chunk, faults))
                trail.append(f"GET page {n}: 200, {len(chunk)} rows.")
                break
        return {"pages": pages, "expected": len(truth), "blocked": False, "trail": trail}

    def check(self, sid: str, pages: list[str], spec: dict, expected: int, as_of: datetime) -> list[dict]:
        rows, errors = extract(sid, pages, spec)
        got = len(rows) + len(errors)
        out = [{"name": "complete", "title": "Every row the source reports was fetched",
                "ok": got >= expected, "evidence": f"{got} of {expected}"}]
        out.append({"name": "schema", "title": "Every row parses into the schema",
                    "ok": bool(rows) and not errors,
                    "evidence": f"{len(errors)} rows failed: {errors[0]}" if errors else f"{len(rows)} rows"})
        lo, hi = as_of - timedelta(days=60), as_of + timedelta(days=30)
        odd = [r for r in rows if not lo <= datetime.strptime(r["observed"], "%Y-%m-%d") <= hi]
        found = f"{len(odd)} outside it" if odd else "all inside"
        out.append({"name": "dates", "title": "Dates fall in a believable range", "ok": bool(rows) and not odd,
                    "evidence": found if rows else "no rows parsed"})
        seen = {r["key"]: r for r in self.db.execute("select * from records where source=?", (sid,))}
        both = [r for r in rows if r["key"] in seen]
        changed = [r for r in both if row_hash(r) != seen[r["key"]]["hash"]]
        example = ""
        if changed:
            a, b = seen[changed[0]["key"]], changed[0]
            f = next(f for f in S.FIELDS if str(a[f]) != str(b[f]))
            example = f": {b['key']} {f} was {a[f]}, now reads {b[f]}"
        agreed = f"{len(both) - len(changed)} of {len(both)} agree{example}"
        out.append({"name": "agrees", "title": "Records already held still read the same",
                    "ok": bool(rows) and len(changed) <= len(both) // 5,
                    "evidence": agreed if rows else "no rows parsed"})
        return out

    def load(self, sid: str, snap: int, rows: list[dict], version: int, via: str) -> dict:
        """Idempotent upsert on (source, key): loading the same snapshot again changes nothing."""
        counts = {"new": 0, "updated": 0, "duplicate": 0}
        with self.db:
            for r in rows:
                h = row_hash(r)
                old = self.db.execute("select hash from records where source=? and key=?", (sid, r["key"])).fetchone()
                if old and old["hash"] == h:
                    counts["duplicate"] += 1
                    continue
                counts["updated" if old else "new"] += 1
                self.db.execute("insert or replace into records values(?,?,?,?,?,?,?,?,?,?)",
                                (sid, *(r[f] for f in S.FIELDS), h, snap, version, self.now().isoformat()))
            self.db.execute("update snapshots set status='loaded', extractor=? where id=?", (version, snap))
            self.db.execute("insert into runs values(?,?,?,?,?,?)", (sid, snap, *counts.values(), via))
        return counts

    def collect(self, sid: str):
        got = self.fetch(sid)
        spec = self.active(sid)
        raw = json.dumps(got["pages"])
        snap = None
        if got["pages"]:
            with self.db:
                snap = self.db.execute(
                    "insert into snapshots(source,cycle,fetched_at,sha,pages,expected,status,extractor) "
                    "values(?,?,?,?,?,?,'held',?)",
                    (sid, self.cycle, self.now().isoformat(), hashlib.sha256(raw.encode()).hexdigest()[:12], raw,
                     got["expected"], spec["version"])).lastrowid
        checks = self.check(sid, got["pages"], spec, got["expected"], self.now())
        ok = all(c["ok"] for c in checks) and not got["blocked"]
        counts = None
        if ok:
            counts = self.load(sid, snap, extract(sid, got["pages"], spec)[0], spec["version"], "scheduled")
        else:
            # what a collector that trusts any 200 response would have written
            truth = {r["key"]: row_hash(r) for r in S.published(S.SOURCES[sid], self.cycle)}
            self.naive_wrong[sid] += sum(truth.get(r["key"]) != row_hash(r)
                                         for r in extract(sid, got["pages"], spec)[0])
            self.note(f"{S.SOURCES[sid].name}: held ({next((c['name'] for c in checks if not c['ok']), 'blocked')})")
        self.last[sid] = {"ok": ok, "checks": checks, "trail": got["trail"], "blocked": got["blocked"],
                          "counts": counts, "sample": got["pages"][0][:700] if got["pages"] else ""}

    def run_cycle(self):
        self.cycle += 1
        for sid in S.SOURCES:
            self.collect(sid)

    def held(self, sid: str) -> list[sqlite3.Row]:
        sql = "select * from snapshots where source=? and status='held' order by id"
        return self.db.execute(sql, (sid,)).fetchall()

    def approve(self, sid: str, spec: dict) -> dict:
        """Adds the extractor version, then replays held raw snapshots through it, oldest first."""
        held = self.held(sid)
        if not held:
            raise ValueError("nothing is held for this source")
        newest = held[-1]
        checks = self.check(sid, json.loads(newest["pages"]), spec, newest["expected"],
                            datetime.fromisoformat(newest["fetched_at"]))
        if not all(c["ok"] for c in checks):
            raise ValueError("that extractor does not pass the checks")
        spec = Extractor(spec, version=self.active(sid)["version"] + 1)
        self.extractors[sid].append(spec)
        total = {"snapshots": 0, "new": 0, "updated": 0, "duplicate": 0, "still_held": 0}
        for s in held:
            pages = json.loads(s["pages"])
            c = self.check(sid, pages, spec, s["expected"], datetime.fromisoformat(s["fetched_at"]))
            if not all(x["ok"] for x in c):
                total["still_held"] += 1
                continue
            n = self.load(sid, s["id"], extract(sid, pages, spec)[0], spec["version"], "replay")
            total["snapshots"] += 1
            for k, v in n.items():
                total[k] += v
        self.last[sid] = {**self.last[sid], "ok": True, "checks": checks, "counts": None}
        self.note(f"{S.SOURCES[sid].name}: extractor v{spec['version']} approved, replayed "
                  f"{total['snapshots']} held snapshot(s), {total['new']} new records")
        return total

    def backfill(self) -> dict:
        """Upstream has recovered: fetch again. Held partial batches are superseded by the complete one."""
        fixed = []
        for sid in S.SOURCES:
            if not self.last[sid]["ok"] and self.faults[sid] & {"partial", "captcha"}:
                self.faults[sid] -= {"partial", "captcha"}
                self.collect(sid)
                if self.last[sid]["ok"]:
                    with self.db:
                        self.db.execute("update snapshots set status='superseded' where source=? and status='held'",
                                        (sid,))
                    self.note(f"{S.SOURCES[sid].name}: backfilled {self.last[sid]['counts']['new']} missing records")
                    fixed.append(sid)
        return {"backfilled": fixed}

    def replay_all(self) -> dict:
        """Replays every loaded snapshot again, to show nothing changes."""
        before = self.checksum()
        total = {"snapshots": 0, "new": 0, "updated": 0, "duplicate": 0}
        for sid in S.SOURCES:
            spec = self.active(sid)
            for s in self.db.execute("select * from snapshots where source=? and status='loaded' and extractor=?",
                                     (sid, spec["version"])).fetchall():
                n = self.load(sid, s["id"], extract(sid, json.loads(s["pages"]), spec)[0], spec["version"], "replay")
                total["snapshots"] += 1
                for k, v in n.items():
                    total[k] += v
        return {**total, "checksum_before": before, "checksum_after": self.checksum()}

    def checksum(self) -> str:
        rows = self.db.execute("select source,hash from records order by source,key").fetchall()
        return hashlib.sha256("".join(r["source"] + r["hash"] for r in rows).encode()).hexdigest()[:12]

    def quality(self, sid: str) -> dict:
        src = S.SOURCES[sid]
        stored = {r["key"]: r for r in self.db.execute("select * from records where source=?", (sid,))}
        window = S.published(src, self.cycle)
        have = [r for r in window if r["key"] in stored]
        correct = [r for r in have if stored[r["key"]]["hash"] == row_hash(r)]
        sql = "select max(cycle) c from snapshots where source=? and status='loaded'"
        last = self.db.execute(sql, (sid,)).fetchone()
        age = (self.cycle - last["c"]) * int(S.CYCLE.total_seconds() // 60) if last["c"] is not None else None
        dup = self.db.execute("select coalesce(sum(duplicate),0) d from runs where source=?", (sid,)).fetchone()["d"]
        traced = self.db.execute("select count(*) n from records r join snapshots s on s.id=r.snapshot_id "
                                 "where r.source=?", (sid,)).fetchone()["n"]
        return {"completeness": round(100 * len(have) / len(window)),
                "correctness": round(100 * len(correct) / len(have)) if have else 0,
                "age_min": age, "fresh": age is not None and age <= src.needed_within_min,
                "duplicates_absorbed": dup, "provenance": round(100 * traced / len(stored)) if stored else 0,
                "records": len(stored)}

    def trace(self, sid: str) -> list[dict]:
        sql = ("select r.key,r.title,r.place,r.observed,r.value,r.extractor,s.id snapshot,s.sha,s.fetched_at "
               "from records r join snapshots s on s.id=r.snapshot_id where r.source=? order by r.key desc limit 5")
        return [dict(r) for r in self.db.execute(sql, (sid,))]


def schedule() -> list[dict]:
    """Interval from how often the source changes and how soon users need it, floored by its rate limit."""
    out = []
    for s in S.SOURCES.values():
        floor = -(-60 * 2 // s.limit_per_hour)  # two pages per fetch
        wanted = min(s.changes_every_min, s.needed_within_min // 2)
        every = max(wanted, floor)
        out.append({"source": s.name, "changes_every_min": s.changes_every_min,
                    "needed_within_min": s.needed_within_min, "rate_floor_min": floor, "every_min": every,
                    "cost_per_day": round(1440 / every * s.cost_per_fetch, 3),
                    "cost_if_every_5_min": round(288 * s.cost_per_fetch, 2),
                    "over_limit_if_every_5_min": floor > 5})
    return out
