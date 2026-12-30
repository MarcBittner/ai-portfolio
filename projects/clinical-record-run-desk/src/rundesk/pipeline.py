"""One partition is one clinic on one day. Rows of a partition are replaced in one SQLite transaction."""

import hashlib
import json
import sqlite3

from rundesk.data import DAYS, FLAKY, LATE_NOTE, LATE_PARTITION, NAMES, NOTES, SITES
from rundesk.extract import extract

MAX_TRIES = 3
FIELDS = ("note_id", "site", "day", "subject", "hba1c", "diabetes", "hba1c_span", "diabetes_span", "version", "run_id", "input_hash")


class Crash(Exception):
    pass


def key(site: str, day: str) -> str:
    return f"{site}/{day}"


class Desk:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute(f"create table rows ({', '.join(FIELDS)}, primary key (note_id))")
        self.notes = {k: list(v) for k, v in NOTES.items()}
        self.version = 1
        self.parts: dict[tuple[str, str], dict[str, object]] = {
            (s, d): {"state": "not run", "done_key": None, "checks": []} for d in DAYS for s in SITES
        }
        self.log: list[str] = []
        self.failures = dict(FLAKY)
        self.crash_armed = False
        self.runs = 0

    def input_hash(self, p: tuple[str, str]) -> str:
        body = json.dumps([[n["id"], n["text"]] for n in self.notes[p]])
        return hashlib.sha256(body.encode()).hexdigest()[:12]

    def run_key(self, p: tuple[str, str]) -> str:
        return f"{self.input_hash(p)}:v{self.version}"

    def stale(self, p: tuple[str, str]) -> bool:
        done = self.parts[p]["done_key"]
        return done is not None and done != self.run_key(p)

    def fetch(self, p: tuple[str, str], name: str) -> list[dict[str, object]] | None:
        for attempt in range(1, MAX_TRIES + 1):
            if self.failures.get(p, 0) > 0:
                self.failures[p] -= 1
                self.log.append(f"{name}: source timed out (try {attempt} of {MAX_TRIES}), next try after {2 ** (attempt - 1)} s (simulated)")
                continue
            return self.notes[p]
        return None

    def run(self, p: tuple[str, str]) -> None:
        name, part = key(*p), self.parts[p]
        if part["done_key"] == self.run_key(p):
            self.log.append(f"{name}: same notes, same reader v{self.version}: skipped, 0 rows written")
            return
        self.runs += 1
        run_id = f"run-{self.runs:03d}"
        notes = self.fetch(p, name)
        if notes is None:
            part["state"] = "failed"
            self.log.append(f"{name}: {run_id} failed, source unreachable")
            return
        rows = []
        for n in notes:
            f = extract(str(n["text"]), self.version)
            subject = "P-" + hashlib.sha256(str(n["patient"]).encode()).hexdigest()[:8]
            rows.append((n["id"], p[0], p[1], subject, f["hba1c"], int(bool(f["diabetes"])), json.dumps(f["hba1c_span"]), json.dumps(f["diabetes_span"]), self.version, run_id, self.input_hash(p)))
        part["checks"] = self.checks(rows)
        bad = [c for c in part["checks"] if not c["ok"]]  # type: ignore[attr-defined]
        if bad:
            part["state"] = "held"
            self.log.append(f"{name}: {run_id} held by quality check ({bad[0]['detail']}), 0 rows delivered")
            return
        try:
            with self.db:
                self.db.execute("delete from rows where site=? and day=?", p)
                for i, row in enumerate(rows):
                    if self.crash_armed and i == 1:
                        self.crash_armed = False
                        raise Crash
                    self.db.execute(f"insert into rows values ({','.join('?' * len(FIELDS))})", row)
        except Crash:
            part["state"] = "failed"
            self.log.append(f"{name}: {run_id} crashed after 1 row, transaction rolled back, nothing half written")
            return
        part["state"], part["done_key"] = "delivered", self.run_key(p)
        self.log.append(f"{name}: {run_id} delivered {len(rows)} rows with reader v{self.version}")

    @staticmethod
    def checks(rows: list[tuple[object, ...]]) -> list[dict[str, object]]:
        out_of_range = [f"{r[0]} HbA1c {r[4]}" for r in rows if r[4] is not None and not 3 <= float(str(r[4])) <= 20]
        leaked = [str(r[0]) for r in rows if any(name in str(v) for v in r for name in NAMES)]
        ids = [r[0] for r in rows]
        return [
            {"name": "HbA1c between 3 and 20 percent", "ok": not out_of_range, "detail": ", ".join(out_of_range) or "all in range"},
            {"name": "no patient name in a delivered row", "ok": not leaked, "detail": ", ".join(leaked) or "none found"},
            {"name": "one row per note", "ok": len(ids) == len(set(ids)), "detail": f"{len(ids)} rows"},
        ]

    def apply(self, action: str) -> None:
        verb, _, arg = action.partition(":")
        if verb == "run_all":
            for p in self.parts:
                self.run(p)
        elif verb == "run":
            site, _, day = arg.partition("/")
            if (site, day) not in self.parts:
                raise ValueError(f"run: no partition {arg!r}")
            self.run((site, day))
        elif verb == "backfill":
            todo = [p for p, v in self.parts.items() if self.stale(p) or v["state"] in ("held", "failed", "not run")]
            self.log.append(f"backfill: {len(todo)} partitions to run")
            for p in todo:
                self.run(p)
        elif verb == "reader" and arg in ("1", "2"):
            self.version = int(arg)
            self.log.append(f"reader set to v{self.version}")
        elif verb == "late_note":
            if LATE_NOTE not in self.notes[LATE_PARTITION]:
                self.notes[LATE_PARTITION].append(LATE_NOTE)
                self.log.append(f"{key(*LATE_PARTITION)}: a late note arrived ({LATE_NOTE['id']})")
        elif verb == "crash":
            self.crash_armed = True
            self.log.append("the next write will crash after its first row")
        else:
            raise ValueError(f"unknown action {action!r}")

    def score(self) -> dict[str, int]:
        right = total = 0
        for notes in self.notes.values():
            for n in notes:
                f = extract(str(n["text"]), self.version)
                a1c, diabetes = n["truth"]  # type: ignore[misc]
                total += 2
                right += (f["hba1c"] == a1c) + (f["diabetes"] == diabetes)
        return {"right": right, "total": total}

    def state(self) -> dict[str, object]:
        cur = self.db.execute("select * from rows order by day, site, note_id")
        rows = [dict(zip(FIELDS, r, strict=True)) for r in cur]
        texts = {n["id"]: n["text"] for v in self.notes.values() for n in v}
        for r in rows:
            r["hba1c_span"], r["diabetes_span"] = json.loads(r["hba1c_span"]), json.loads(r["diabetes_span"])
            r["text"] = texts[r["note_id"]]
        parts = [
            {"key": key(*p), "site": p[0], "day": p[1], "notes": len(self.notes[p]), "stale": self.stale(p), "state": v["state"], "checks": v["checks"]}
            for p, v in self.parts.items()
        ]
        return {"version": self.version, "partitions": parts, "rows": rows, "log": self.log[::-1], "score": self.score(), "crash_armed": self.crash_armed}


def replay(actions: list[str]) -> dict[str, object]:
    desk = Desk()
    for a in actions:
        desk.apply(a)
    return desk.state()
