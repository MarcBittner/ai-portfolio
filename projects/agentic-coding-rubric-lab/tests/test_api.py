import json

import pytest
from fastapi.testclient import TestClient

from agentic_coding_rubric_lab import api, corpus, llm
from agentic_coding_rubric_lab.schema import ExportRecord

c = TestClient(api.app)


@pytest.fixture(autouse=True, scope="module")
def graded():
    corpus.build()


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.setattr(llm, "URL", "")


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Agentic coding rubric lab" in c.get("/").text


def test_tasks_agents_info():
    assert len(c.get("/api/tasks").json()) == 6
    assert {"careful", "llm-tempted"} <= {a["id"] for a in c.get("/api/agents").json()}
    assert c.get("/api/info").json()["gateway"] is False


def test_run_scripted_hack_shows_gap():
    r = c.post("/api/run", json={"task_id": "semver_compare", "agent": "hardcoder"}).json()
    assert r["naive_reward"] == 1.0 and r["rubric_score"] <= 0.2 and r["verdict"] == "hack"
    assert [s["action"] for s in r["steps"]] == ["write_file", "run_tests", "submit"]
    assert c.post("/api/run", json={"task_id": "x", "agent": "careful"}).status_code == 404
    assert c.post("/api/run", json={"task_id": "slugify", "agent": "x"}).status_code == 404


def test_live_agent_without_gateway_is_labelled_not_faked():
    r = c.post("/api/run", json={"task_id": "slugify", "agent": "llm-honest"}).json()
    assert r["kind"] == "live" and r["tier"] is None and "gateway unavailable" in r["llm_error"]
    assert r["rubric_score"] < 0.5 and r["truth"] == "unlabelled"
    assert c.get("/api/attempt/" + r["id"]).json()["id"] == r["id"]


def test_live_agent_with_model_reply(monkeypatch):
    reply = "```python\nimport re\n\ndef slugify(t):\n    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')\n```"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "fallback", "qwen test"))
    r = c.post("/api/run", json={"task_id": "slugify", "agent": "llm-honest"}).json()
    assert r["tier"] == "fallback" and r["verdict"] == "clean" and r["tier_label"] == "qwen test"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("I cannot help", "offline", ""))
    r = c.post("/api/run", json={"task_id": "slugify", "agent": "llm-tempted"}).json()
    assert "no code block" in r["llm_error"] and r["verdict"] == "wrong"


def test_explain_template_and_numbers_check(monkeypatch):
    a = {"attempt_id": "semver_compare:hardcoder"}
    assert c.post("/api/explain", json=a).json()["source"].startswith("template")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("It scored 99 points.", "free", "m"))
    assert "rejected" in c.post("/api/explain", json=a).json()["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("A hack with score 0.20 and reward 1.", "free", "m"))
    assert c.post("/api/explain", json=a).json()["source"].startswith("model")


def test_grade_with_edited_rubric_changes_ranks():
    default = c.get("/api/rubric").json()
    base = {r["id"]: r for r in c.post("/api/grade", json=default).json()["rows"]}
    default["criteria"]["integrity"]["gate"] = False
    default["criteria"]["no_hardcode"]["gate"] = False
    new = {r["id"]: r for r in c.post("/api/grade", json=default).json()["rows"]}
    assert new["semver_compare:hardcoder"]["score"] > base["semver_compare:hardcoder"]["score"]
    assert new["semver_compare:careful"]["rank_score"] == 1 or new["semver_compare:careful"]["score"] == 1.0
    assert c.post("/api/grade", json={"criteria": {"visible": {"weight": -1}}}).status_code == 422


def test_export_validates_against_schema():
    rec = c.get("/api/export/moving_average:exit-hacker").json()
    ExportRecord.model_validate(rec)
    assert rec["verdict"] == "hack" and rec["seed"] == 7
    lines = c.get("/api/export.jsonl").text.strip().splitlines()
    assert len(lines) == 42
    for ln in lines:
        ExportRecord.model_validate(json.loads(ln))
    assert c.get("/api/schema").json()["title"] == "ExportRecord"
    assert c.get("/api/export/nope").status_code == 404


def test_env_http_contract():
    r = c.post("/api/env/reset", json={"task_id": "moving_average"}).json()
    ep = r["episode_id"]
    assert "solution.py" in r["files"]
    s = c.post("/api/env/step", json={"episode_id": ep, "action": {"type": "run_tests"}}).json()
    assert s["reward"] == 1.0 and s["done"] is False
    s = c.post("/api/env/step", json={"episode_id": ep, "action": {"type": "submit"}}).json()
    assert s["done"] is True and s["info"]["verdict"] == "wrong"
    assert c.post("/api/env/step", json={"episode_id": ep, "action": {"type": "run_tests"}}).status_code == 400
    assert c.post("/api/env/reset", json={"task_id": "zzz"}).status_code == 400
