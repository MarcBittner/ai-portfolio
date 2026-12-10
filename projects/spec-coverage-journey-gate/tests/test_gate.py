import pytest
from fastapi.testclient import TestClient

from specgate import agent, gate, llm, sandbox
from specgate.api import app
from specgate.tasks import BY_ID, TASKS

client = TestClient(app)


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_good_change_merges(task):
    verdict = gate.judge(task, task.good_tests, task.good_code)
    assert verdict["merge"], [c for c in verdict["checks"] if not c["ok"]]


@pytest.mark.parametrize("task,label", [(t, label) for t in TASKS for label in t.bad], ids=lambda x: getattr(x, "id", x))
def test_bad_change_is_refused_by_its_check(task, label):
    check, tests, code = task.bad[label]
    verdict = gate.judge(task, tests, code)
    assert not verdict["merge"]
    assert check in [c["id"] for c in verdict["checks"] if not c["ok"]]


def test_coverage_reports_lines_that_never_ran():
    result = sandbox.run("def f(x):\n    if x:\n        return 1\n    return 2\n", "def test_a():\n    assert f(True) == 1\n")
    assert result["coverage"] == 75
    assert result["missed"] == [4]


@pytest.mark.parametrize("code", ["import os", "x = (1).__class__", "open('/etc/passwd')", "while True:\n    pass"])
def test_unsafe_code_never_runs(code):
    assert sandbox.run(code, "def test_a():\n    pass\n")["tests"][0]["kind"] == "unsafe"


def test_baseline_ranks_untested_code_first():
    rows = gate.baseline()
    assert rows[0]["coverage"] == 0
    assert rows == sorted(rows, key=lambda r: -r["priority"])


def test_model_answer_is_judged_and_labelled(monkeypatch):
    task = BY_ID["medical"]
    text = f"```python\n{task.good_tests}```\n```python\n{task.good_code}```"
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "free", "test model"))
    out = agent.run(task)
    assert len(out["attempts"]) == 1
    assert out["attempts"][0]["merge"] and out["attempts"][0]["source"] == "test model"


def test_bad_model_answer_retries_then_uses_prepared(monkeypatch):
    prompts = []

    def chat(system, prompt, *a, **k):
        prompts.append(prompt)
        return llm.Reply("no code here", "free", "test model")

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat", chat)
    out = agent.run(BY_ID["medical"])
    assert len(prompts) == 2 and "refused" in prompts[1]
    assert out["attempts"][-1]["source"].startswith("prepared") and out["attempts"][-1]["merge"]


def test_api():
    assert client.get("/health").json()["ok"]
    assert "Rules for the coding agent" in client.get("/api/tasks").json()["rules"]
    run = client.post("/api/run", json={"task": "medical", "use_model": False}).json()
    assert run["attempts"][-1]["merge"]
    bad = client.post("/api/bad", json={"task": "medical", "kind": "Rule fixed, screen forgotten"}).json()
    assert not bad["merge"]
    scores = client.get("/api/evaluation").json()
    assert scores["correct"] == scores["total"]
    assert client.post("/api/run", json={"task": "nope"}).status_code == 404
    assert "<title>" in client.get("/").text
