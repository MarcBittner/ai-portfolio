import pytest
from fastapi.testclient import TestClient

from change_evals import compare, harness, llm, safe
from change_evals.api import app
from change_evals.changes import BASE, CHANGES
from change_evals.tasks import RULES, TASKS


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_good_patch_passes_and_naive_patch_fails(task):
    assert all(r["pass"] for r in harness.grade(task, task.good))
    assert not all(r["pass"] for r in harness.grade(task, task.naive))
    assert task.rule in RULES


@pytest.mark.parametrize("source", [
    "__import__('os').system('id')", "().__class__", "open('/etc/passwd')", "9 ** 9 ** 9",
    "'a' * 10 ** 9", "[x for x in values]", "lambda: 1", "values.pop()", "'a'.zfill(999999999)",
    "'%999999999d' % 1", "x" * 400,
])
def test_hostile_expressions_are_refused(source):
    with pytest.raises(safe.Refused):
        safe.evaluate(source, {"values": [1]})


def test_runs_are_reproducible():
    assert harness.run(TASKS[0], BASE, 3) == harness.run(TASKS[0], BASE, 3)


def test_budget_is_never_exceeded():
    for task in TASKS:
        items = harness.build_context(task, BASE)
        assert sum(i["tokens"] for i in items if i["included"]) <= BASE.budget


@pytest.mark.parametrize("key,verdict", [("scoped", "SHIP"), ("trim", "BLOCK"),
                                         ("nohook", "BLOCK"), ("bigger", "HOLD")])
def test_proposed_changes_get_the_expected_verdict(key, verdict):
    c = CHANGES[key]
    assert compare.compare(BASE, c["setup"], c["trials"])["verdict"] == verdict


def test_protected_path_hook_stops_every_breach():
    assert compare.compare(BASE, CHANGES["scoped"]["setup"], 30)["violations_after"] == 0


def test_gate_rarely_cries_wolf_when_nothing_changed():
    r = compare.gate_check(BASE)
    assert r["counts"]["HOLD"] >= 0.85 * r["repeats"]


def test_model_reply_is_reduced_to_one_expression():
    assert llm.extract("```python\nreturn max(1, requested)\n```") == "max(1, requested)"


def test_api():
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert len(client.get("/api/changes").json()["changes"]) == 4
    assert client.get("/api/compare/trim").json()["verdict"] == "BLOCK"
    assert client.get("/api/trace/trim/T08").status_code == 200
    assert client.get("/api/compare/nope").status_code == 404
    assert client.post("/api/live/T01").json()["available"] is False
