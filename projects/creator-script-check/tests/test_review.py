import hashlib
import json

from fastapi.testclient import TestClient

from app import review
from app.main import app

client = TestClient(app)
ROWS = review.rows()


def test_the_key_is_the_one_the_model_run_started_from():
    for scripts, answers in (("scripts.json", "answers.json"), ("first_run_scripts.json", "first_run.json")):
        digest = hashlib.sha256((review.DATA / scripts).read_bytes()).hexdigest()
        assert digest == review.load(answers)["key_sha256"]


def test_saved_answers_match_what_the_model_said():
    for row in ROWS:
        raw = row["ai"]["raw"]
        said = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        assert all(row["ai"][k] == said[k] for k in ("verdict", "sure", "sentence"))
        assert row["ai"]["sentence"] is None or row["ai"]["sentence"] in row["text"]
        assert row["text"] not in review.load("answers.json")["prompt"]


def test_counts_at_every_limit():
    assert len(ROWS) == 60
    before = None
    for sure in range(50, review.NEVER + 1):
        got = client.get("/api/review", params={"sure": sure}).json()
        alone = [r for r in ROWS if r["ai"]["sure"] >= sure]
        assert got["read"] == 60 - len(alone)
        assert got["right_alone"] == sum(r["ai"]["verdict"] == r["label"]["verdict"] for r in alone)
        assert got["right_alone"] + len(got["slipped"]) + len(got["stopped"]) + got["read"] == 60
        assert all(ROWS[n - 1]["label"]["verdict"] == "stop" for n in got["slipped"])
        assert before is None or (got["read"] >= before["read"] and len(got["slipped"]) <= len(before["slipped"]))
        before = got
    assert before["read"] == 60 and before["hours_saved"] == 0


def test_lowest_limit_without_slips():
    safe = client.get("/api/case").json()["safe"]["sure"]
    assert review.counts(ROWS, safe)["slipped"] == []
    assert review.counts(ROWS, safe - 1)["slipped"]


def test_limit_outside_the_range_is_refused():
    assert client.get("/api/review", params={"sure": 49}).status_code == 422
    assert client.get("/api/review", params={"sure": 102}).status_code == 422
    assert client.get("/nothing").status_code == 404
