from __future__ import annotations

import json
import math
import sqlite3
import time
from datetime import UTC, datetime

from . import db
from .cache import TTLCache
from .security import Identity, redact


class ApiProblem(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def audit(db_path: str, actor: str, action: str, resource: str, outcome: str, detail: str = "") -> None:
    conn = db.connect(db_path)
    try:
        with conn:
            conn.execute(
                "INSERT INTO audit_log (at, actor, action, resource, outcome, detail) VALUES (?, ?, ?, ?, ?, ?)",
                (now_iso(), actor, action, resource, outcome, redact(detail)),
            )
    finally:
        conn.close()


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def query_questions(
    db_path: str,
    topic: str | None,
    difficulty: str | None,
    q: str | None,
    limit: int,
    offset: int,
) -> tuple[list[dict], float]:
    clauses = []
    params: list[object] = []
    if topic:
        clauses.append("topic = ?")
        params.append(topic)
    if difficulty:
        clauses.append("difficulty = ?")
        params.append(difficulty)
    if q:
        like = "%" + _escape_like(q.lower()) + "%"
        clauses.append("(lower(title) LIKE ? ESCAPE '\\' OR lower(tags) LIKE ? ESCAPE '\\')")
        params.extend([like, like])
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT id, title, topic, difficulty, tags, created_at FROM questions{where} ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    conn = db.connect(db_path)
    try:
        started = time.perf_counter()
        rows = conn.execute(sql, params).fetchall()
        elapsed_ms = (time.perf_counter() - started) * 1000.0
    finally:
        conn.close()
    return [dict(r) for r in rows], elapsed_ms


def get_question(db_path: str, question_id: int) -> dict | None:
    conn = db.connect(db_path)
    try:
        row = conn.execute(
            "SELECT id, title, body, topic, difficulty, tags, choices, created_at, updated_at FROM questions WHERE id = ?",
            (question_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    out = dict(row)
    out["choices"] = json.loads(out["choices"])
    return out


def create_question(db_path: str, data: dict) -> dict:
    created = now_iso()
    choices_json = json.dumps(data["choices"])
    tags = ",".join(data["tags"])
    conn = db.connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO questions (title, body, topic, difficulty, tags, choices, answer_index, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (data["title"], data["body"], data["topic"], data["difficulty"], tags, choices_json, data["answer_index"], created, created),
            )
            qid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO questions_unindexed (id, title, body, topic, difficulty, tags, choices, answer_index, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (qid, data["title"], data["body"], data["topic"], data["difficulty"], tags, choices_json, data["answer_index"], created, created),
            )
    finally:
        conn.close()
    return {
        "id": qid,
        "title": data["title"],
        "body": data["body"],
        "topic": data["topic"],
        "difficulty": data["difficulty"],
        "tags": data["tags"],
        "choices": data["choices"],
        "answer_index": data["answer_index"],
        "created_at": created,
    }


def _load_session(conn: sqlite3.Connection, session_id: int) -> dict | None:
    session = conn.execute(
        "SELECT id, learner_id, topic, difficulty, status, created_at, completed_at FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    if session is None:
        return None
    rows = conn.execute(
        "SELECT si.id AS item_id, si.position, si.question_id, si.selected_index, si.is_correct, si.answered_at, "
        "q.title, q.body, q.topic, q.difficulty, q.tags, q.choices, q.answer_index "
        "FROM session_items si JOIN questions q ON q.id = si.question_id "
        "WHERE si.session_id = ? ORDER BY si.position",
        (session_id,),
    ).fetchall()
    items = []
    for row in rows:
        answered = row["answered_at"] is not None
        items.append(
            {
                "item_id": int(row["item_id"]),
                "position": int(row["position"]),
                "question": {
                    "id": int(row["question_id"]),
                    "title": row["title"],
                    "body": row["body"],
                    "topic": row["topic"],
                    "difficulty": row["difficulty"],
                    "tags": row["tags"],
                    "choices": json.loads(row["choices"]),
                },
                "answered": answered,
                "selected_index": row["selected_index"],
                "is_correct": None if row["is_correct"] is None else bool(row["is_correct"]),
                "answered_at": row["answered_at"],
                "correct_index": int(row["answer_index"]) if answered else None,
            }
        )
    return {
        "id": int(session["id"]),
        "learner_id": int(session["learner_id"]),
        "topic": session["topic"],
        "difficulty": session["difficulty"],
        "status": session["status"],
        "created_at": session["created_at"],
        "completed_at": session["completed_at"],
        "items": items,
    }


def create_session(db_path: str, identity: Identity, topic: str, difficulty: str, size: int) -> dict:
    if topic not in db.TOPICS:
        raise ApiProblem(422, f"unknown topic; allowed: {', '.join(db.TOPICS)}")
    conn = db.connect(db_path)
    try:
        total = int(
            conn.execute(
                "SELECT COUNT(*) FROM questions WHERE topic = ? AND difficulty = ?",
                (topic, difficulty),
            ).fetchone()[0]
        )
        if total < size:
            raise ApiProblem(422, f"not enough questions for {topic}/{difficulty}: requested {size}, available {total}")
        offset = (identity.id * 7) % max(1, total - size + 1)
        rows = conn.execute(
            "SELECT id FROM questions WHERE topic = ? AND difficulty = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            (topic, difficulty, size, offset),
        ).fetchall()
        created = now_iso()
        with conn:
            cur = conn.execute(
                "INSERT INTO sessions (learner_id, topic, difficulty, status, created_at) VALUES (?, ?, ?, 'open', ?)",
                (identity.id, topic, difficulty, created),
            )
            session_id = int(cur.lastrowid)
            conn.executemany(
                "INSERT INTO session_items (session_id, question_id, position) VALUES (?, ?, ?)",
                [(session_id, int(r["id"]), pos) for pos, r in enumerate(rows)],
            )
        session = _load_session(conn, session_id)
    finally:
        conn.close()
    audit(
        db_path,
        identity.handle,
        "session.create",
        f"session:{session_id}",
        "created",
        f"learner {identity.handle} ({identity.email_masked}) started {topic}/{difficulty} session {session_id} with {size} items",
    )
    return session if session is not None else {}


def get_session(db_path: str, identity: Identity, session_id: int) -> dict:
    conn = db.connect(db_path)
    try:
        session = _load_session(conn, session_id)
    finally:
        conn.close()
    if session is None or session["learner_id"] != identity.id:
        audit(
            db_path,
            identity.handle,
            "session.read",
            f"session:{session_id}",
            "deny",
            f"learner {identity.handle} ({identity.email_masked}) cannot read session {session_id}",
        )
        raise ApiProblem(404, "session not found")
    return session


def submit_answer(db_path: str, identity: Identity, session_id: int, item_id: int, selected_index: int) -> dict:
    conn = db.connect(db_path)
    try:
        session = _load_session(conn, session_id)
        if session is None or session["learner_id"] != identity.id:
            audit(
                db_path,
                identity.handle,
                "session.answer",
                f"session:{session_id}",
                "deny",
                f"learner {identity.handle} ({identity.email_masked}) cannot answer in session {session_id}",
            )
            raise ApiProblem(404, "session not found")
        item = conn.execute(
            "SELECT si.id, si.answered_at, si.question_id, q.topic, q.choices, q.answer_index "
            "FROM session_items si JOIN questions q ON q.id = si.question_id WHERE si.session_id = ? AND si.id = ?",
            (session_id, item_id),
        ).fetchone()
        if item is None:
            raise ApiProblem(404, "session item not found")
        if item["answered_at"] is not None:
            raise ApiProblem(409, "this item was already answered")
        choices = json.loads(item["choices"])
        if selected_index >= len(choices):
            raise ApiProblem(422, f"selected_index must be between 0 and {len(choices) - 1}")
        answer_index = int(item["answer_index"])
        correct = selected_index == answer_index
        answered_at = now_iso()
        with conn:
            conn.execute(
                "UPDATE session_items SET selected_index = ?, is_correct = ?, answered_at = ? WHERE id = ?",
                (selected_index, 1 if correct else 0, answered_at, item_id),
            )
            conn.execute(
                "INSERT INTO attempts (learner_id, question_id, session_id, topic, selected_index, is_correct, answered_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (identity.id, int(item["question_id"]), session_id, item["topic"], selected_index, 1 if correct else 0, answered_at),
            )
            remaining = int(
                conn.execute(
                    "SELECT COUNT(*) FROM session_items WHERE session_id = ? AND answered_at IS NULL",
                    (session_id,),
                ).fetchone()[0]
            )
            if remaining == 0:
                conn.execute("UPDATE sessions SET status = 'completed', completed_at = ? WHERE id = ?", (answered_at, session_id))
                new_status = "completed"
            else:
                new_status = "open"
    finally:
        conn.close()
    from . import jobs

    job_id, job_status, deduped = jobs.enqueue_job(
        db_path,
        "recompute_progress",
        {"learner_id": identity.id},
        dedupe_key=f"rollup:{identity.id}",
    )
    audit(
        db_path,
        identity.handle,
        "session.answer",
        f"session:{session_id}/item:{item_id}",
        "allow",
        f"learner {identity.handle} ({identity.email_masked}) answered item {item_id}; correct={correct}; job={job_id}",
    )
    return {
        "item_id": item_id,
        "question_id": int(item["question_id"]),
        "correct": correct,
        "correct_index": answer_index,
        "selected_index": selected_index,
        "session_status": new_status,
        "job": {"id": job_id, "status": job_status, "deduped": deduped},
    }


def compute_rollup(db_path: str, learner_id: int, job_id: int | None = None, now: datetime | None = None) -> dict:
    current = now or datetime.now(UTC)
    conn = db.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT topic, is_correct, answered_at FROM attempts WHERE learner_id = ? ORDER BY id",
            (learner_id,),
        ).fetchall()
        acc: dict[str, list] = {}
        for row in rows:
            topic = str(row["topic"])
            correct = int(row["is_correct"])
            try:
                ts = datetime.fromisoformat(row["answered_at"])
            except ValueError:
                continue
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
            days = max(0.0, (current - ts).total_seconds() / 86400.0)
            weight = 1.0 / (1.0 + days / 30.0)
            bucket = acc.setdefault(topic, [0, 0, [], []])
            bucket[0] += 1
            bucket[1] += correct
            bucket[2].append(weight)
            bucket[3].append(weight if correct else 0.0)
        computed_at = current.isoformat()
        topics = []
        with conn:
            conn.execute("DELETE FROM progress_rollups WHERE learner_id = ?", (learner_id,))
            for topic in sorted(acc):
                attempts, correct, weights, correct_weights = acc[topic]
                weight_sum = math.fsum(weights)
                mastery = math.fsum(correct_weights) / weight_sum if weight_sum > 0 else 0.0
                mastery = round(mastery, 4)
                conn.execute(
                    "INSERT INTO progress_rollups (learner_id, topic, attempts, correct, mastery, computed_at, last_job_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (learner_id, topic, attempts, correct, mastery, computed_at, job_id),
                )
                topics.append({"topic": topic, "attempts": attempts, "correct": correct, "mastery": mastery})
        return {"learner_id": learner_id, "attempts": len(rows), "topics": topics, "computed_at": computed_at}
    finally:
        conn.close()


def get_progress(db_path: str, identity: Identity) -> dict:
    if identity.role != "learner":
        audit(db_path, identity.handle, "progress.read", f"learner:{identity.id}", "deny", f"role {identity.role} has no personal progress")
        raise ApiProblem(403, "progress is readable only by its owner")
    conn = db.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT topic, attempts, correct, mastery, computed_at, last_job_id FROM progress_rollups "
            "WHERE learner_id = ? ORDER BY mastery DESC, topic",
            (identity.id,),
        ).fetchall()
        pending = None
        for job in conn.execute(
            "SELECT id, status, created_at, started_at, finished_at, payload FROM jobs "
            "WHERE kind = 'recompute_progress' AND status IN ('queued', 'running') ORDER BY id DESC"
        ).fetchall():
            try:
                payload = json.loads(job["payload"])
            except (TypeError, ValueError):
                continue
            if int(payload.get("learner_id", -1)) == identity.id:
                pending = {
                    "id": int(job["id"]),
                    "status": job["status"],
                    "created_at": job["created_at"],
                    "started_at": job["started_at"],
                    "finished_at": job["finished_at"],
                }
                break
    finally:
        conn.close()
    topics = [dict(r) for r in rows]
    computed_at = max((r["computed_at"] for r in rows), default=None)
    return {
        "learner": identity.handle,
        "computed_at": computed_at,
        "attempts": sum(int(t["attempts"]) for t in topics),
        "correct": sum(int(t["correct"]) for t in topics),
        "topics": topics,
        "pending_job": pending,
    }


def get_job(db_path: str, identity: Identity, job_id: int) -> dict:
    from . import jobs

    conn = db.connect(db_path)
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise ApiProblem(404, "job not found")
    row_dict = dict(row)
    job = jobs.job_public(row_dict)
    if identity.role != "admin" and job.get("learner_id") != identity.id:
        raise ApiProblem(404, "job not found")
    return job


def review_summary(db_path: str, identity: Identity) -> dict:
    if identity.role not in ("reviewer", "admin"):
        audit(db_path, identity.handle, "review.read", "review:summary", "deny", f"role {identity.role} denied")
        raise ApiProblem(403, "reviewer or admin role required")
    conn = db.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT topic, COUNT(*) AS attempts, SUM(is_correct) AS correct, COUNT(DISTINCT learner_id) AS learners "
            "FROM attempts GROUP BY topic ORDER BY topic"
        ).fetchall()
        learner_count = int(conn.execute("SELECT COUNT(DISTINCT learner_id) FROM attempts").fetchone()[0])
    finally:
        conn.close()
    topics = []
    for row in rows:
        attempts = int(row["attempts"])
        correct = int(row["correct"] or 0)
        topics.append(
            {
                "topic": row["topic"],
                "attempts": attempts,
                "correct": correct,
                "accuracy": round(correct / attempts, 4) if attempts else 0.0,
            }
        )
    return {
        "learners": learner_count,
        "topics": topics,
        "note": "Aggregate counts only; no learner identifiers, emails, or answer text.",
    }


def list_audit(db_path: str, identity: Identity, limit: int = 50) -> dict:
    if identity.role not in ("admin", "reviewer"):
        audit(db_path, identity.handle, "audit.read", "audit", "deny", f"role {identity.role} denied")
        raise ApiProblem(403, "admin or reviewer role required")
    conn = db.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT id, at, actor, action, resource, outcome, detail FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return {"entries": [dict(r) for r in rows]}


def _timing_summary(values: list[float]) -> dict:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return {"avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "runs": 0}
    return {
        "avg_ms": round(math.fsum(ordered) / n, 4),
        "p50_ms": round(ordered[n // 2], 4),
        "p95_ms": round(ordered[min(n - 1, int(n * 0.95))], 4),
        "runs": n,
    }


def bench_search(db_path: str, cache: TTLCache, runs: int = 60) -> dict:
    from . import jobs

    topic, difficulty, limit = "databases", "medium", 20
    legacy_sql = (
        "SELECT id, title, created_at FROM questions_unindexed "
        "WHERE topic = ? AND difficulty = ? ORDER BY created_at DESC LIMIT ?"
    )
    optimized_sql = (
        "SELECT id, title, created_at FROM questions "
        "WHERE topic = ? AND difficulty = ? ORDER BY created_at DESC LIMIT ?"
    )
    conn = db.connect(db_path)
    try:
        legacy_plan = [r["detail"] for r in conn.execute("EXPLAIN QUERY PLAN " + legacy_sql, (topic, difficulty, limit)).fetchall()]
        optimized_plan = [r["detail"] for r in conn.execute("EXPLAIN QUERY PLAN " + optimized_sql, (topic, difficulty, limit)).fetchall()]
        legacy_rows = conn.execute(legacy_sql, (topic, difficulty, limit)).fetchall()
        optimized_rows = conn.execute(optimized_sql, (topic, difficulty, limit)).fetchall()
        same_results = [int(r["id"]) for r in legacy_rows] == [int(r["id"]) for r in optimized_rows]
        for _ in range(5):
            conn.execute(legacy_sql, (topic, difficulty, limit)).fetchall()
            conn.execute(optimized_sql, (topic, difficulty, limit)).fetchall()
        legacy_ms: list[float] = []
        optimized_ms: list[float] = []
        for _ in range(runs):
            start = time.perf_counter()
            conn.execute(legacy_sql, (topic, difficulty, limit)).fetchall()
            legacy_ms.append((time.perf_counter() - start) * 1000.0)
            start = time.perf_counter()
            conn.execute(optimized_sql, (topic, difficulty, limit)).fetchall()
            optimized_ms.append((time.perf_counter() - start) * 1000.0)
        question_count = int(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0])
        heavy = conn.execute(
            "SELECT learner_id, COUNT(*) AS n FROM attempts GROUP BY learner_id ORDER BY n DESC LIMIT 1"
        ).fetchone()
        heavy_learner_id = int(heavy["learner_id"]) if heavy is not None else 0
        heavy_attempts = int(heavy["n"]) if heavy is not None else 0
    finally:
        conn.close()

    key = f"questions:{topic}:{difficulty}:{limit}:0"
    cache.delete(key)
    cached_rows, _ = query_questions(db_path, topic, difficulty, None, limit, 0)
    cache.set(key, cached_rows)
    uncached_ms: list[float] = []
    cached_ms: list[float] = []
    for _ in range(runs):
        start = time.perf_counter()
        query_questions(db_path, topic, difficulty, None, limit, 0)
        uncached_ms.append((time.perf_counter() - start) * 1000.0)
    hit = None
    for _ in range(runs):
        start = time.perf_counter()
        hit = cache.get(key)
        cached_ms.append((time.perf_counter() - start) * 1000.0)

    inline_result: dict = {}
    inline_ms = 0.0
    if heavy_learner_id:
        start = time.perf_counter()
        inline_result = compute_rollup(db_path, heavy_learner_id)
        inline_ms = (time.perf_counter() - start) * 1000.0
    start = time.perf_counter()
    job_id, job_status, deduped = jobs.enqueue_job(
        db_path,
        "recompute_progress",
        {"learner_id": heavy_learner_id},
        dedupe_key=f"rollup:{heavy_learner_id}" if heavy_learner_id else None,
    )
    enqueue_ms = (time.perf_counter() - start) * 1000.0

    legacy_summary = {**_timing_summary(legacy_ms), "plan": legacy_plan}
    optimized_summary = {**_timing_summary(optimized_ms), "plan": optimized_plan}
    speedup = round(legacy_summary["avg_ms"] / optimized_summary["avg_ms"], 2) if optimized_summary["avg_ms"] > 0 else None
    return {
        "dataset": {
            "questions": question_count,
            "heavy_learner_attempts": heavy_attempts,
            "query": {"topic": topic, "difficulty": difficulty, "limit": limit},
        },
        "query": {
            "legacy": legacy_summary,
            "optimized": optimized_summary,
            "same_results": same_results,
            "speedup": speedup,
        },
        "cache": {
            "key": key,
            "ttl_seconds": cache.ttl,
            "uncached": _timing_summary(uncached_ms),
            "cached": _timing_summary(cached_ms),
            "cache_hit": hit is not None,
            "stats": cache.stats(),
        },
        "background": {
            "inline_rollup_ms": round(inline_ms, 4),
            "enqueue_ms": round(enqueue_ms, 4),
            "attempts_processed": int(inline_result.get("attempts", 0)),
            "queued_job": {"id": job_id, "status": job_status, "deduped": deduped},
        },
    }
