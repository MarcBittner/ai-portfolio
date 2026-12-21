from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta

DEFAULT_DB_PATH = os.environ.get("PRACTICE_DB_PATH", "/tmp/practice_api.db")

TOPICS = (
    "algorithms",
    "api-design",
    "concurrency",
    "data-structures",
    "databases",
    "networking",
    "python",
    "security",
    "system-design",
    "testing",
)

DIFFICULTIES = ("easy", "medium", "hard")

DEMO_IDENTITIES = (
    ("maya", "maya@example.com", "learner", "demo-learner-maya-token"),
    ("devon", "devon@example.com", "learner", "demo-learner-devon-token"),
    ("reviewer", "reviewer@example.com", "reviewer", "demo-reviewer-token"),
    ("admin", "admin@example.com", "admin", "demo-admin-token"),
)

_KEYWORDS = {
    "algorithms": (
        "two pointers",
        "sliding window",
        "binary search",
        "graph traversal",
        "dynamic programming",
        "greedy choice",
        "heap ordering",
        "backtracking",
        "prefix sums",
        "interval merge",
    ),
    "api-design": (
        "idempotency key",
        "pagination cursor",
        "rate limit",
        "versioning",
        "error envelope",
        "conditional request",
        "webhook retry",
        "batch endpoint",
        "openapi schema",
        "deprecation window",
    ),
    "concurrency": (
        "worker pool",
        "backpressure",
        "lock ordering",
        "atomic claim",
        "race condition",
        "async queue",
        "deadlock avoidance",
        "cancellation",
        "semaphore",
        "thread safety",
    ),
    "data-structures": (
        "hash map",
        "balanced tree",
        "ring buffer",
        "bloom filter",
        "union find",
        "trie",
        "segment tree",
        "lru cache",
        "skip list",
        "priority queue",
    ),
    "databases": (
        "covering index",
        "query plan",
        "composite index",
        "write amplification",
        "transaction isolation",
        "migration backfill",
        "connection pool",
        "vacuum",
        "foreign key",
        "partial index",
    ),
    "networking": (
        "keep alive",
        "dns caching",
        "tls handshake",
        "connection reuse",
        "retry budget",
        "load balancing",
        "circuit breaker",
        "timeout budget",
        "grpc framing",
        "http caching",
    ),
    "python": (
        "generator pipeline",
        "context manager",
        "asyncio task group",
        "dataclass",
        "type hint",
        "memory view",
        "exception group",
        "descriptor",
        "import cycle",
        "iterators",
    ),
    "security": (
        "token hashing",
        "input validation",
        "sql injection",
        "least privilege",
        "rate limiting",
        "pii redaction",
        "session fixation",
        "path traversal",
        "csrf token",
        "audit trail",
    ),
    "system-design": (
        "read replica",
        "cache invalidation",
        "sharded queue",
        "eventual consistency",
        "idempotent consumer",
        "failover",
        "health check",
        "graceful drain",
        "capacity estimate",
        "hot key",
    ),
    "testing": (
        "fixture scope",
        "property test",
        "contract test",
        "clock injection",
        "flaky test",
        "boundary case",
        "mutation test",
        "integration test",
        "golden file",
        "coverage gap",
    ),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS learners (
    id INTEGER PRIMARY KEY,
    handle TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('learner', 'reviewer', 'admin')),
    token_hash TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    tags TEXT NOT NULL,
    choices TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_questions_topic_difficulty_created
    ON questions (topic, difficulty, created_at DESC, id DESC);

-- Unindexed copy of the bank used only by the measured bottleneck check, so the
-- before/after comparison runs the same query against two real tables.
CREATE TABLE IF NOT EXISTS questions_unindexed (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    tags TEXT NOT NULL,
    choices TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learners(id),
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'completed')),
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_learner ON sessions (learner_id, created_at DESC);

CREATE TABLE IF NOT EXISTS session_items (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    question_id INTEGER NOT NULL REFERENCES questions(id),
    position INTEGER NOT NULL,
    selected_index INTEGER,
    is_correct INTEGER,
    answered_at TEXT,
    UNIQUE (session_id, position)
);
CREATE INDEX IF NOT EXISTS idx_items_session ON session_items (session_id, position);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    learner_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    session_id INTEGER,
    topic TEXT NOT NULL,
    selected_index INTEGER NOT NULL,
    is_correct INTEGER NOT NULL,
    answered_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_learner_topic ON attempts (learner_id, topic);

CREATE TABLE IF NOT EXISTS progress_rollups (
    learner_id INTEGER NOT NULL REFERENCES learners(id),
    topic TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    mastery REAL NOT NULL,
    computed_at TEXT NOT NULL,
    last_job_id INTEGER,
    PRIMARY KEY (learner_id, topic)
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    dedupe_key TEXT,
    payload TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'done', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    run_after REAL NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    last_error TEXT,
    result TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_status_run_after ON jobs (status, run_after);
CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_pending_dedupe
    ON jobs (dedupe_key) WHERE status IN ('queued', 'running') AND dedupe_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    outcome TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);
"""


def connect(db_path: str | os.PathLike[str]) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _seed_questions(conn: sqlite3.Connection, count: int) -> None:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    per_cell = len(TOPICS) * len(DIFFICULTIES)
    rows = []
    for i in range(count):
        topic = TOPICS[i % len(TOPICS)]
        difficulty = DIFFICULTIES[(i // len(TOPICS)) % len(DIFFICULTIES)]
        keywords = _KEYWORDS[topic]
        kw = keywords[(i // per_cell) % len(keywords)]
        label = topic.replace("-", " ")
        title = f"{kw.title()} — {label} practice question {i + 1}"
        body = f"Synthetic {difficulty} {topic} item about {kw}. Choose the best answer for a {label} interview."
        choices = [f"Option {chr(65 + k)}: {kw} variant {k + 1}" for k in range(4)]
        answer_index = i % 4
        tags = f"{topic},{TOPICS[(i + 3) % len(TOPICS)]}"
        created = (base + timedelta(seconds=i * 75)).isoformat()
        rows.append((i + 1, title, body, topic, difficulty, tags, json.dumps(choices), answer_index, created, created))
    columns = "(id, title, body, topic, difficulty, tags, choices, answer_index, created_at, updated_at)"
    placeholders = "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    conn.executemany(f"INSERT INTO questions {columns} VALUES {placeholders}", rows)
    conn.executemany(f"INSERT INTO questions_unindexed {columns} VALUES {placeholders}", rows)


def _seed_learners(conn: sqlite3.Connection) -> None:
    for handle, email, role, token in DEMO_IDENTITIES:
        conn.execute(
            "INSERT INTO learners (handle, email, role, token_hash) VALUES (?, ?, ?, ?)",
            (handle, email, role, _token_hash(token)),
        )


def _mix(value: int) -> int:
    """Deterministic 32-bit mixer so seeded history is varied and reproducible."""
    x = (value * 2654435761) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 2246822519) & 0xFFFFFFFF
    x ^= x >> 13
    return x


def _seed_attempts(conn: sqlite3.Connection, history_attempts: int) -> None:
    row = conn.execute("SELECT id FROM learners WHERE handle = 'maya'").fetchone()
    if row is None:
        return
    maya_id = int(row["id"])
    question_count = int(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0])
    if question_count == 0:
        return
    now = datetime.now(UTC)
    start = now - timedelta(days=60)
    span_seconds = 60 * 86400
    rows = []
    for i in range(history_attempts):
        qid = (i * 7919) % question_count + 1
        topic = TOPICS[(qid - 1) % len(TOPICS)]
        threshold = 45 + TOPICS.index(topic) * 4
        h = _mix(i * 1000003 + qid)
        correct = 1 if (h % 100) < threshold else 0
        answer_index = (qid - 1) % 4
        selected = answer_index if correct else (answer_index + 1 + (h >> 8) % 3) % 4
        answered_at = (start + timedelta(seconds=(span_seconds * i) / max(1, history_attempts))).isoformat()
        rows.append((maya_id, qid, None, topic, selected, correct, answered_at))
    conn.executemany(
        "INSERT INTO attempts (learner_id, question_id, session_id, topic, selected_index, is_correct, answered_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    devon = conn.execute("SELECT id FROM learners WHERE handle = 'devon'").fetchone()
    if devon is not None:
        devon_id = int(devon["id"])
        rows = []
        for i in range(12):
            qid = (i * 101) % question_count + 1
            topic = TOPICS[(qid - 1) % len(TOPICS)]
            correct = 1 if i % 2 == 0 else 0
            answered_at = (now - timedelta(days=30 - i)).isoformat()
            rows.append((devon_id, qid, None, topic, 0, correct, answered_at))
        conn.executemany(
            "INSERT INTO attempts (learner_id, question_id, session_id, topic, selected_index, is_correct, answered_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            rows,
        )


def init_db(db_path: str | os.PathLike[str], question_count: int = 8000, history_attempts: int = 4000) -> dict[str, int]:
    conn = connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        existing = int(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0])
        if existing == 0:
            with conn:
                _seed_questions(conn, question_count)
                _seed_learners(conn)
                _seed_attempts(conn, history_attempts)
            from . import core

            for r in conn.execute("SELECT id FROM learners ORDER BY id").fetchall():
                core.compute_rollup(str(db_path), int(r["id"]), job_id=None)
        return {
            "questions": int(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]),
            "learners": int(conn.execute("SELECT COUNT(*) FROM learners").fetchone()[0]),
            "attempts": int(conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]),
        }
    finally:
        conn.close()
