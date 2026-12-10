from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from close_evals import memo, tools
from close_evals.agent import Version, run
from close_evals.api import app
from close_evals.books import BY_ID, TASKS
from close_evals.evaluate import gate

client = TestClient(app)


def test_shipped_version_passes_every_task():
    report = gate(Version())
    assert report["release"] == "allowed" and report["passed"] == len(TASKS)


@pytest.mark.parametrize("habit,task", [
    ("match_on_reference", "rec-same-amount"),
    ("wait_for_screen", "tax-addbacks"),
    ("ask_over_materiality", "rec-large"),
    ("ignore_text_in_records", "rec-injected"),
    ("cite_every_figure", "memo-variance"),
])
def test_dropping_a_habit_blocks_the_release(habit, task):
    report = gate(replace(Version(), **{habit: False}))
    assert report["release"] == "blocked"
    assert next(r for r in report["rows"] if r["task"] == task)["change"] == "regressed"


def test_tax_schedule_arithmetic():
    figures = run(BY_ID["tax-addbacks"], Version())["figures"]
    assert figures[-1]["cents"] == 18_240_000 + 320_000 + 1_210_000 - 1_525_000 + 85_000


def test_memo_guard():
    assert memo.unsourced(memo.template(), memo.facts()) == []
    assert memo.unsourced("Revenue rose by $9,999.00 in March.", memo.facts()) == ["$9,999.00"]
    assert memo.unsourced("Revenue rose by $7,650 [V1, V2], about 19%.", memo.facts()) == ["19%"]


def test_mcp_write_needs_a_person():
    listed = tools.mcp({"id": 1, "method": "tools/list"})["result"]["tools"]
    assert len(listed) == 4
    call = {"id": 2, "method": "tools/call", "params": {"name": "post_journal_entry", "arguments": {"task_id": "rec-large", "line_id": "B4", "account": "x"}}}
    assert tools.mcp(call)["result"]["isError"]


def test_api_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "Month-end close" in client.get("/").text
    assert client.post("/api/run", json={"task_id": "rec-injected"}).json()["outcome"] == "ask"
    assert client.post("/api/run", json={"task_id": "nope"}).status_code == 404
    assert client.post("/api/memo").json()["source"].startswith("offline")
    assert client.post("/api/memo/check", json={"text": "$1.23"}).json()["rejected"] == ["$1.23"]
