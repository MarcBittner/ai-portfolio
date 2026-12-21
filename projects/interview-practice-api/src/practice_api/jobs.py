from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime

from . import db


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _recompute_progress(db_path: str, payload: dict, job_id: int) -> dict:
    from . import core

    return core.compute_rollup(db_path, int(payload["learner_id"]), job_id=job_id)


HANDLERS = {"recompute_progress": _recompute_progress}


def enqueue_job(
    db_path: str,
    kind: str,
    payload: dict,
    dedupe_key: str | None = None,
    run_after: float | None = None,
) -> tuple[int, str, bool]:
    """Insert a queued job, or reuse a pending one with the same dedupe key. Returns (job_id, status, deduped)."""
    now = time.time()
    due = now if run_after is None else run_after
    created = _now_iso()
    conn = db.connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                "INSERT OR IGNORE INTO jobs (kind, dedupe_key, payload, status, attempts, max_attempts, run_after, created_at) "
                "VALUES (?, ?, ?, 'queued', 0, 3, ?, ?)",
                (kind, dedupe_key, json.dumps(payload, separators=(",", ":")), due, created),
            )
            if cur.rowcount == 1:
                return int(cur.lastrowid), "queued", False
        row = conn.execute(
            "SELECT id, status FROM jobs WHERE dedupe_key = ? AND status IN ('queued', 'running') ORDER BY id DESC LIMIT 1",
            (dedupe_key,),
        ).fetchone()
        if row is not None:
            return int(row["id"]), str(row["status"]), True
        with conn:
            cur = conn.execute(
                "INSERT INTO jobs (kind, dedupe_key, payload, status, attempts, max_attempts, run_after, created_at) "
                "VALUES (?, NULL, ?, 'queued', 0, 3, ?, ?)",
                (kind, json.dumps(payload, separators=(",", ":")), due, created),
            )
            return int(cur.lastrowid), "queued", False
    finally:
        conn.close()


def claim_next_job(db_path: str, now: float | None = None) -> dict | None:
    current = time.time() if now is None else now
    conn = db.connect(db_path)
    try:
        candidates = conn.execute(
            "SELECT id FROM jobs WHERE status = 'queued' AND run_after <= ? ORDER BY run_after, id LIMIT 5",
            (current,),
        ).fetchall()
        for candidate in candidates:
            with conn:
                cur = conn.execute(
                    "UPDATE jobs SET status = 'running', attempts = attempts + 1, started_at = ? WHERE id = ? AND status = 'queued'",
                    (_now_iso(), candidate["id"]),
                )
            if cur.rowcount == 1:
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (candidate["id"],)).fetchone()
                return dict(row) if row is not None else None
        return None
    finally:
        conn.close()


def _finish(db_path: str, job_id: int, status: str, result: str | None, error: str | None, run_after: float | None) -> None:
    conn = db.connect(db_path)
    try:
        with conn:
            if status == "queued":
                conn.execute(
                    "UPDATE jobs SET status = 'queued', run_after = ?, last_error = ? WHERE id = ?",
                    (run_after, error, job_id),
                )
            else:
                conn.execute(
                    "UPDATE jobs SET status = ?, finished_at = ?, result = ?, last_error = ? WHERE id = ?",
                    (status, _now_iso(), result, error, job_id),
                )
    finally:
        conn.close()


def execute_claimed(db_path: str, job: dict, now: float | None = None) -> dict:
    current = time.time() if now is None else now
    job_id = int(job["id"])
    kind = str(job["kind"])
    try:
        payload = json.loads(job["payload"])
        handler = HANDLERS[kind]
        result = handler(db_path, payload, job_id)
        _finish(db_path, job_id, "done", json.dumps(result), None, None)
        return {"id": job_id, "kind": kind, "status": "done", "result": result}
    except Exception as exc:  # job failures are recorded and retried, never raised to the caller
        attempts = int(job["attempts"])
        max_attempts = int(job["max_attempts"])
        error = f"{type(exc).__name__}: {exc}"[:300]
        if attempts >= max_attempts:
            _finish(db_path, job_id, "failed", None, error, None)
            return {"id": job_id, "kind": kind, "status": "failed", "error": error}
        backoff = float(2**attempts)
        _finish(db_path, job_id, "queued", None, error, current + backoff)
        return {"id": job_id, "kind": kind, "status": "queued", "error": error, "retry_in_seconds": backoff}


def drain_jobs(db_path: str, now: float | None = None, max_jobs: int = 50) -> list[dict]:
    processed = []
    for _ in range(max_jobs):
        job = claim_next_job(db_path, now=now)
        if job is None:
            break
        processed.append(execute_claimed(db_path, job, now=now))
    return processed


def job_public(row: dict) -> dict:
    try:
        payload = json.loads(row["payload"])
    except (TypeError, ValueError):
        payload = {}
    result = None
    if row.get("result"):
        try:
            result = json.loads(row["result"])
        except (TypeError, ValueError):
            result = None
    duration_ms = None
    if row.get("started_at") and row.get("finished_at"):
        try:
            started = datetime.fromisoformat(row["started_at"])
            finished = datetime.fromisoformat(row["finished_at"])
            duration_ms = round((finished - started).total_seconds() * 1000.0, 3)
        except ValueError:
            duration_ms = None
    return {
        "id": int(row["id"]),
        "kind": row["kind"],
        "status": row["status"],
        "attempts": int(row["attempts"]),
        "max_attempts": int(row["max_attempts"]),
        "learner_id": payload.get("learner_id"),
        "created_at": row["created_at"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "duration_ms": duration_ms,
        "last_error": row["last_error"],
        "result": result,
    }


class JobWorker(threading.Thread):
    def __init__(self, db_path: str, interval: float = 0.05) -> None:
        super().__init__(name="practice-job-worker", daemon=True)
        self.db_path = db_path
        self.interval = interval
        self._stop_event = threading.Event()

    def run(self) -> None:
        while not self._stop_event.is_set():
            try:
                worked = drain_jobs(self.db_path, max_jobs=10)
            except Exception:  # keep the worker alive; failed jobs are recorded in the table
                worked = []
            if not worked:
                self._stop_event.wait(self.interval)

    def stop(self) -> None:
        self._stop_event.set()
        self.join(timeout=3)
