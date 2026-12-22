"""One throwaway platform per request: a database, and a job queue and search index that its backup does not cover."""

import json
import sqlite3

from .releases import RELEASES, Release, plan

ACTIONS = ["upgrade", "rollback", "restore", "replay", "requeue", "reindex"]

SEED = [
    (1, "Ingest field reports", "running", "intake", "Source verified by J1"),
    (2, "Summarise maintenance logs", "waiting review", "analysis", "Hold until units confirmed"),
    (3, "Match parts requests", "running", "supply", "Two part numbers corrected by hand"),
    (4, "Draft shift handover", "done", "operations", "Approved"),
    (5, "Index new manuals", "running", "intake", "Skip appendix C"),
]
LIVE_WRITES = [
    (101, "Route urgent repair ticket", "queued", "supply"),
    (102, "Summarise sensor alerts", "queued", "analysis"),
    (103, "Rebuild weekly readiness report", "queued", "operations"),
]


class DrillError(ValueError):
    pass


class Platform:
    def __init__(self, release: Release):
        self.release = release
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            "CREATE TABLE runs (id INTEGER PRIMARY KEY, title TEXT, status TEXT, owner TEXT, review_notes TEXT)"
        )
        self.db.executemany("INSERT INTO runs VALUES (?,?,?,?,?)", SEED)
        self.db.commit()
        self.index = {row[0]: row[1] for row in SEED}
        self.queue = [{"order": "flat", "body": json.dumps({"run_id": row[0]})} for row in SEED if row[2] == "running"]
        self.accepted = [row[0] for row in SEED]
        self.write_log: list[tuple] = []
        self.snapshot: sqlite3.Connection | None = None
        self.version = "old"
        self.events: list[str] = []

    def _owner_columns(self) -> list[str]:
        mode = "owner" if self.version == "old" else self.release.owner_column
        return ["owner", "team"] if mode == "both" else [mode]

    def _write(self, run_id: int, title: str, status: str, owner: str) -> None:
        columns = ["id", "title", "status", *self._owner_columns()]
        values = [run_id, title, status, *[owner] * len(self._owner_columns())]
        self.db.execute(f"INSERT INTO runs ({','.join(columns)}) VALUES ({','.join('?' * len(values))})", values)
        self.db.commit()

    def _message(self, run_id: int) -> dict:
        fmt = "flat" if self.version == "old" else self.release.job_format
        body = {}
        if fmt in ("flat", "both"):
            body["run_id"] = run_id
        if fmt in ("nested", "both"):
            body["run"] = {"id": run_id}
        return {"order": fmt, "body": json.dumps(body)}

    def upgrade(self) -> None:
        if self.snapshot is not None:
            raise DrillError("this release is already deployed")
        self.snapshot = sqlite3.connect(":memory:")
        self.db.backup(self.snapshot)
        self.db.executescript(self.release.sql)
        self.version = "new"
        for run_id, title, status, owner in LIVE_WRITES:
            self._write(run_id, title, status, owner)
            self.index[run_id] = title
            self.queue.append(self._message(run_id))
            self.accepted.append(run_id)
            self.write_log.append((run_id, title, status, owner))
        self.events.append("Snapshot taken, migration applied, new pods accepted 3 runs from users.")

    def rollback(self) -> None:
        self.version = "old"
        self.events.append("helm rollback: old pods are back. The database, queue and index were not touched.")

    def restore(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.snapshot.backup(self.db)
        self.version = "old"
        self.events.append("Database restored from the pre-upgrade snapshot. Old pods are back.")

    def replay(self) -> None:
        if self.version != "old":
            raise DrillError("restore or roll back first: replay runs through the old version")
        present = {r[0] for r in self.db.execute("SELECT id FROM runs")}
        missing = [w for w in self.write_log if w[0] not in present]
        for write in missing:
            self._write(*write)
        self.events.append(f"Replayed {len(missing)} accepted writes from the write log.")

    def requeue(self) -> None:
        running = [r[0] for r in self.db.execute("SELECT id FROM runs WHERE status IN ('running','queued')")]
        self.queue = [self._message(run_id) for run_id in running]
        self.events.append(f"Queue emptied and rebuilt from the database: {len(running)} jobs.")

    def reindex(self) -> None:
        self.index = dict(self.db.execute("SELECT id, title FROM runs").fetchall())
        self.events.append(f"Search index rebuilt from the database: {len(self.index)} entries.")

    def read_runs(self) -> list[dict]:
        columns = ["id", "title", "status", *self._owner_columns()]
        if self.release.id != "2.3-drop-review-notes" or self.version == "old":
            columns.append("review_notes")
        rows = self.db.execute(f"SELECT {','.join(columns)} FROM runs ORDER BY id").fetchall()
        return [dict(zip(columns, row)) for row in rows]

    def checks(self) -> list[dict]:
        out = []

        def add(name: str, ok: bool, detail: str) -> None:
            out.append({"name": name, "ok": ok, "detail": detail})

        try:
            add("API can read workflow runs", True, f"{len(self.read_runs())} runs returned")
        except sqlite3.OperationalError as exc:
            add("API can read workflow runs", False, str(exc))

        readable = {"run_id"} if self.version == "old" else {"run_id", "run"}
        stuck = sum(not readable & json.loads(m["body"]).keys() for m in self.queue)
        add("Agent worker can handle every queued job", stuck == 0,
            f"{len(self.queue)} queued" if not stuck else f"{stuck} of {len(self.queue)} jobs have no 'run_id' field")

        present = {r[0] for r in self.db.execute("SELECT id FROM runs")}
        lost = [i for i in self.accepted if i not in present]
        add("Every run a user submitted is still there", not lost,
            f"{len(present)} of {len(self.accepted)}" if not lost else "lost runs " + ", ".join(map(str, lost)))

        try:
            notes = dict(self.db.execute("SELECT id, review_notes FROM runs").fetchall())
            changed = [row[0] for row in SEED if notes.get(row[0]) != row[4]]
            add("Reviewers' notes match the backup", not changed,
                "all 5 match" if not changed else f"{len(changed)} differ")
        except sqlite3.OperationalError as exc:
            add("Reviewers' notes match the backup", False, str(exc))

        ghosts = sorted(set(self.index) - present)
        unindexed = sorted(present - set(self.index))
        add("Search matches the database", not ghosts and not unindexed,
            f"{len(self.index)} entries" if not ghosts and not unindexed
            else f"{len(ghosts)} results point at nothing, {len(unindexed)} runs not searchable")
        return out


def run(release_id: str, actions: list[str]) -> dict:
    release = RELEASES.get(release_id)
    if release is None:
        raise DrillError("unknown release")
    platform = Platform(release)
    for action in actions:
        if action not in ACTIONS:
            raise DrillError("unknown action")
        if action != "upgrade" and platform.snapshot is None:
            raise DrillError("deploy the release first")
        getattr(platform, action)()
    checks = platform.checks()
    try:
        runs = platform.read_runs()
    except sqlite3.OperationalError:
        runs = []
    return {
        "release": release.id,
        "deployed": platform.snapshot is not None,
        "serving": "previous version" if platform.version == "old" else f"release {release.id.split('-')[0]}",
        "healthy": all(c["ok"] for c in checks),
        "checks": checks,
        "events": platform.events,
        "runs": runs,
        "plan": plan(release),
    }
