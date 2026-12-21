from __future__ import annotations

import json

from conftest import TOKENS, auth
from practice_api import db, jobs


def make_session(client, handle: str = "maya", topic: str = "databases", difficulty: str = "medium", size: int = 3):
    return client.post("/api/sessions", json={"topic": topic, "difficulty": difficulty, "size": size}, headers=auth(handle))


def test_health_and_meta_do_not_leak_raw_email_or_tokens(env):
    client, _db_path, _app = env
    assert client.get("/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["question_count"] == 600
    assert meta["difficulties"] == ["easy", "medium", "hard"]
    assert len(meta["identities"]) == 4
    raw = json.dumps(meta)
    for handle, email, _role, token in db.DEMO_IDENTITIES:
        assert email not in raw
        assert token not in raw
        assert any(i["handle"] == handle for i in meta["identities"])
    assert any(i["email_masked"] == "m***@example.com" for i in meta["identities"])


def test_question_list_cache_then_hit_and_answer_key_withheld(env):
    client, _db_path, _app = env
    first = client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    assert first.status_code == 200
    data = first.json()
    assert data["cache"] == "miss"
    assert data["db_queries"] == 1
    assert data["count"] == 5
    item = data["items"][0]
    assert set(item) == {"id", "title", "topic", "difficulty", "tags", "created_at"}
    second = client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    assert second.status_code == 200
    assert second.json()["cache"] == "hit"
    assert second.json()["db_queries"] == 0
    assert second.json()["items"] == data["items"]
    detail = client.get(f"/api/questions/{item['id']}")
    assert detail.status_code == 200
    question = detail.json()["question"]
    assert "answer_index" not in question
    assert len(question["choices"]) == 4
    searched = client.get("/api/questions", params={"q": "index", "limit": 5})
    assert searched.status_code == 200
    assert searched.json()["cache"] == "bypass"


def test_question_query_validation(env):
    client, _db_path, _app = env
    assert client.get("/api/questions", params={"topic": "astrology"}).status_code == 422
    assert client.get("/api/questions", params={"difficulty": "brutal"}).status_code == 422
    assert client.get("/api/questions", params={"limit": 500}).status_code == 422
    assert client.get("/api/questions", params={"offset": -1}).status_code == 422


def test_auth_required_for_personal_endpoints(env):
    client, _db_path, _app = env
    assert client.post("/api/sessions", json={"topic": "databases"}).status_code == 401
    assert client.get("/api/progress").status_code == 401
    bad = {"Authorization": "Bearer not-a-real-token"}
    assert client.get("/api/progress", headers=bad).status_code == 401
    assert client.post("/api/sessions", json={"topic": "databases"}, headers=bad).status_code == 401


def test_session_ownership_and_answer_flow_with_background_job(env):
    client, db_path, _app = env
    created = make_session(client, "maya", "databases", "medium", 3)
    assert created.status_code == 201
    session = created.json()
    sid = session["id"]
    assert session["status"] == "open"
    assert len(session["items"]) == 3
    for item in session["items"]:
        assert "answer_index" not in item["question"]
        assert item["correct_index"] is None
        assert item["answered"] is False

    assert client.get(f"/api/sessions/{sid}", headers=auth("maya")).status_code == 200
    assert client.get(f"/api/sessions/{sid}", headers=auth("devon")).status_code == 404
    assert client.post(
        f"/api/sessions/{sid}/answers",
        json={"item_id": session["items"][0]["item_id"], "selected_index": 0},
        headers=auth("devon"),
    ).status_code == 404

    before = client.get("/api/progress", headers=auth("maya")).json()
    first_item = session["items"][0]["item_id"]
    answered = client.post(
        f"/api/sessions/{sid}/answers",
        json={"item_id": first_item, "selected_index": 0},
        headers=auth("maya"),
    )
    assert answered.status_code == 200
    result = answered.json()
    assert result["correct_index"] in range(4)
    assert result["correct"] == (result["selected_index"] == result["correct_index"])
    job_id = result["job"]["id"]
    assert result["job"]["status"] == "queued"
    assert result["job"]["deduped"] is False

    duplicate = client.post(
        f"/api/sessions/{sid}/answers",
        json={"item_id": first_item, "selected_index": 1},
        headers=auth("maya"),
    )
    assert duplicate.status_code == 409

    second_item = session["items"][1]["item_id"]
    second = client.post(
        f"/api/sessions/{sid}/answers",
        json={"item_id": second_item, "selected_index": 1},
        headers=auth("maya"),
    )
    assert second.status_code == 200
    assert second.json()["job"]["id"] == job_id
    assert second.json()["job"]["deduped"] is True
    assert "maya@example.com" not in json.dumps(result)

    processed = jobs.drain_jobs(db_path)
    assert len(processed) == 1
    assert processed[0]["status"] == "done"
    job = client.get(f"/api/jobs/{job_id}", headers=auth("maya")).json()
    assert job["status"] == "done"
    assert job["learner_id"] == 1
    assert job["result"]["attempts"] == 202
    assert client.get(f"/api/jobs/{job_id}", headers=auth("devon")).status_code == 404
    assert client.get(f"/api/jobs/{job_id}", headers=auth("admin")).status_code == 200

    after = client.get("/api/progress", headers=auth("maya")).json()
    assert after["attempts"] == before["attempts"] + 2
    assert after["pending_job"] is None
    assert after["computed_at"] is not None
    assert all(0.0 <= t["mastery"] <= 1.0 for t in after["topics"])

    third = session["items"][2]["item_id"]
    final = client.post(
        f"/api/sessions/{sid}/answers",
        json={"item_id": third, "selected_index": 2},
        headers=auth("maya"),
    )
    assert final.status_code == 200
    assert final.json()["session_status"] == "completed"
    assert client.get(f"/api/sessions/{sid}", headers=auth("maya")).json()["status"] == "completed"
    assert client.get(f"/api/sessions/{sid}", headers=auth("maya")).json()["items"][0]["correct_index"] is not None


def test_session_and_answer_input_validation(env):
    client, _db_path, _app = env
    assert make_session(client, topic="astrology").status_code == 422
    assert make_session(client, size=0).status_code == 422
    assert make_session(client, size=99).status_code == 422
    assert client.post("/api/sessions", json={"topic": "databases", "difficulty": "brutal"}, headers=auth("maya")).status_code == 422
    session = make_session(client, size=1).json()
    item_id = session["items"][0]["item_id"]
    assert client.post(f"/api/sessions/{session['id']}/answers", json={"item_id": item_id, "selected_index": 99}, headers=auth("maya")).status_code == 422
    assert client.post(f"/api/sessions/{session['id']}/answers", json={"item_id": item_id, "selected_index": 4}, headers=auth("maya")).status_code == 422
    assert client.post(f"/api/sessions/{session['id']}/answers", json={"item_id": 999999, "selected_index": 0}, headers=auth("maya")).status_code == 404
    assert client.get("/api/sessions/999999", headers=auth("maya")).status_code == 404


def test_question_create_rbac_validation_cache_invalidation_and_sql_injection(env):
    client, _db_path, _app = env
    payload = {
        "title": "Index selectivity drill",
        "body": "Which column order makes the composite index usable for this filter and sort?",
        "topic": "databases",
        "difficulty": "medium",
        "tags": ["index", "query-plan"],
        "choices": ["created_at first", "topic then difficulty then created_at", "answer_index first", "id only"],
        "answer_index": 1,
    }
    assert client.post("/api/questions", json=payload, headers=auth("maya")).status_code == 403
    assert client.post("/api/questions", json=payload, headers=auth("reviewer")).status_code == 403
    assert client.post("/api/questions", json=payload).status_code == 401

    bad_cases = [
        {**payload, "choices": ["only one"], "answer_index": 0},
        {**payload, "answer_index": 9},
        {**payload, "title": "bad\x00title"},
        {**payload, "topic": "astrology"},
        {**payload, "title": "x" * 300},
        {**payload, "choices": ["same", "same"], "answer_index": 0},
        {**payload, "tags": ["t" * 40]},
    ]
    for bad in bad_cases:
        resp = client.post("/api/questions", json=bad, headers=auth("admin"))
        assert resp.status_code == 422, bad

    client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    hit = client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    assert hit.json()["cache"] == "hit"
    created = client.post("/api/questions", json=payload, headers=auth("admin"))
    assert created.status_code == 201
    assert created.json()["cache_keys_cleared"] >= 1
    fresh = client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    assert fresh.json()["cache"] == "miss"
    assert any(item["title"] == payload["title"] for item in fresh.json()["items"])

    injection = {**payload, "title": "SQLi '; DROP TABLE questions; --", "choices": ["a", "b"], "answer_index": 0}
    injected = client.post("/api/questions", json=injection, headers=auth("admin"))
    assert injected.status_code == 201
    listed = client.get("/api/questions", params={"topic": "databases", "difficulty": "medium", "limit": 5})
    assert listed.status_code == 200
    assert listed.json()["count"] == 5
    assert any("DROP TABLE" in item["title"] for item in listed.json()["items"])
    bench = client.get("/api/bench/search", params={"runs": 10}).json()
    assert bench["query"]["same_results"] is True


def test_review_and_audit_rbac_and_pii_redaction(env):
    client, _db_path, _app = env
    make_session(client, "maya", "databases", "medium", 2)
    assert client.get("/api/review/summary", headers=auth("maya")).status_code == 403
    summary = client.get("/api/review/summary", headers=auth("reviewer"))
    assert summary.status_code == 200
    summary_text = json.dumps(summary.json())
    assert "maya" not in summary_text
    assert "maya@example.com" not in summary_text
    assert summary.json()["topics"]
    assert "answer" in summary.json()["note"].lower()

    assert client.get("/api/audit", headers=auth("maya")).status_code == 403
    audit = client.get("/api/audit", headers=auth("admin"))
    assert audit.status_code == 200
    entries = audit.json()["entries"]
    assert entries
    audit_text = json.dumps(entries)
    assert "maya@example.com" not in audit_text
    assert "m***@example.com" in audit_text
    for token in TOKENS.values():
        assert token not in audit_text
    assert any(e["outcome"] == "deny" for e in entries)
    assert any(e["action"] == "session.create" and e["outcome"] == "created" for e in entries)
    assert client.get("/api/audit", headers=auth("reviewer")).status_code == 200


def test_bench_measures_real_query_cache_and_background_paths(env):
    client, _db_path, _app = env
    bench = client.get("/api/bench/search", params={"runs": 10})
    assert bench.status_code == 200
    data = bench.json()
    assert data["dataset"]["questions"] == 600
    legacy_plan = " ".join(data["query"]["legacy"]["plan"])
    optimized_plan = " ".join(data["query"]["optimized"]["plan"])
    assert "SCAN" in legacy_plan
    assert "USING INDEX" in optimized_plan or "USING COVERING INDEX" in optimized_plan
    assert data["query"]["same_results"] is True
    assert data["query"]["legacy"]["runs"] == 10
    assert data["query"]["optimized"]["runs"] == 10
    assert data["cache"]["cache_hit"] is True
    assert data["cache"]["uncached"]["runs"] == 10
    assert data["cache"]["cached"]["runs"] == 10
    assert data["background"]["inline_rollup_ms"] >= 0.0
    assert data["background"]["enqueue_ms"] >= 0.0
    assert data["background"]["attempts_processed"] >= 200
    assert data["background"]["queued_job"]["status"] in ("queued", "running", "done")


def test_job_retry_backoff_then_failure_without_sleeping(env):
    client, db_path, _app = env
    job_id, status, deduped = jobs.enqueue_job(db_path, "missing_kind", {"learner_id": 1}, dedupe_key="retry-test", run_after=1000.0)
    assert status == "queued"
    assert deduped is False
    same_id, same_status, is_deduped = jobs.enqueue_job(db_path, "missing_kind", {"learner_id": 1}, dedupe_key="retry-test", run_after=1000.0)
    assert same_id == job_id
    assert same_status == "queued"
    assert is_deduped is True

    first = jobs.drain_jobs(db_path, now=1000.0)
    assert len(first) == 1
    assert first[0]["status"] == "queued"
    assert first[0]["retry_in_seconds"] == 2.0
    assert jobs.drain_jobs(db_path, now=1001.0) == []

    second = jobs.drain_jobs(db_path, now=1002.0)
    assert second[0]["status"] == "queued"
    assert second[0]["retry_in_seconds"] == 4.0

    third = jobs.drain_jobs(db_path, now=1006.0)
    assert third[0]["status"] == "failed"
    job = client.get(f"/api/jobs/{job_id}", headers=auth("admin")).json()
    assert job["status"] == "failed"
    assert job["attempts"] == 3
    assert "missing_kind" in job["last_error"]


def test_non_learner_cannot_read_personal_progress(env):
    client, _db_path, _app = env
    assert client.get("/api/progress", headers=auth("reviewer")).status_code == 403
    assert client.get("/api/progress", headers=auth("admin")).status_code == 403
    assert client.get("/api/progress", headers=auth("devon")).status_code == 200
