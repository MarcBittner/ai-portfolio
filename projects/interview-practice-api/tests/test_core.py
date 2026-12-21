from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from practice_api import db
from practice_api.cache import TTLCache
from practice_api.core import compute_rollup
from practice_api.security import mask_email, redact


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_ttl_cache_hit_miss_and_expiry_with_injected_clock():
    clock = FakeClock()
    cache = TTLCache(ttl=30.0, max_entries=8, clock=clock)
    assert cache.get("k") is None
    cache.set("k", {"value": 1})
    assert cache.get("k") == {"value": 1}
    clock.advance(29.0)
    assert cache.get("k") == {"value": 1}
    clock.advance(2.0)
    assert cache.get("k") is None
    stats = cache.stats()
    assert stats["hits"] == 2
    assert stats["misses"] == 2
    assert stats["entries"] == 0


def test_ttl_cache_evicts_oldest_when_full():
    clock = FakeClock()
    cache = TTLCache(ttl=60.0, max_entries=2, clock=clock)
    cache.set("a", 1)
    clock.advance(1.0)
    cache.set("b", 2)
    clock.advance(1.0)
    cache.set("c", 3)
    stats = cache.stats()
    assert stats["entries"] == 2
    assert stats["evictions"] == 1
    assert cache.get("a") is None
    assert cache.get("c") == 3


def test_cache_clear_prefix_only_removes_matching_keys():
    cache = TTLCache(ttl=60.0)
    cache.set("questions:a", 1)
    cache.set("questions:b", 2)
    cache.set("other:c", 3)
    removed = cache.clear_prefix("questions:")
    assert removed == 2
    assert cache.get("questions:a") is None
    assert cache.get("other:c") == 3


def test_mask_email_and_redact():
    assert mask_email("maya@example.com") == "m***@example.com"
    assert mask_email("no-at-sign") == "***"
    text = redact("maya@example.com presented demo-learner-maya-token")
    assert "maya@example.com" not in text
    assert "m***@example.com" in text
    assert "demo-learner-maya-token" not in text
    assert "[redacted-token]" in text


def test_compute_rollup_weights_recent_answers_more(tmp_path):
    db_path = str(tmp_path / "rollup.db")
    db.init_db(db_path, question_count=40, history_attempts=0)
    conn = db.connect(db_path)
    try:
        maya_id = int(conn.execute("SELECT id FROM learners WHERE handle = 'maya'").fetchone()["id"])
        now = datetime(2026, 6, 1, tzinfo=UTC)
        old = (now - timedelta(days=30)).isoformat()
        fresh = (now - timedelta(days=0)).isoformat()
        with conn:
            conn.execute("DELETE FROM attempts WHERE learner_id = ?", (maya_id,))
            conn.execute(
                "INSERT INTO attempts (learner_id, question_id, session_id, topic, selected_index, is_correct, answered_at) "
                "VALUES (?, ?, NULL, 'databases', 0, 1, ?)",
                (maya_id, 1, old),
            )
            conn.execute(
                "INSERT INTO attempts (learner_id, question_id, session_id, topic, selected_index, is_correct, answered_at) "
                "VALUES (?, ?, NULL, 'databases', 0, 0, ?)",
                (maya_id, 2, fresh),
            )
    finally:
        conn.close()
    result = compute_rollup(db_path, maya_id, job_id=7, now=now)
    assert result["attempts"] == 2
    topic = result["topics"][0]
    assert topic["topic"] == "databases"
    assert topic["attempts"] == 2
    assert topic["correct"] == 1
    old_weight = 1.0 / (1.0 + 30.0 / 30.0)
    fresh_weight = 1.0
    expected = round(math.fsum([old_weight]) / math.fsum([old_weight, fresh_weight]), 4)
    assert topic["mastery"] == expected
    conn = db.connect(db_path)
    try:
        row = conn.execute("SELECT mastery, last_job_id FROM progress_rollups WHERE learner_id = ?", (maya_id,)).fetchone()
    finally:
        conn.close()
    assert row["mastery"] == expected
    assert row["last_job_id"] == 7
