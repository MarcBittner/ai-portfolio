import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from proofbench import ai, prove, samples
from proofbench.main import app
from proofbench.prove import Exercise

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def spray() -> Exercise:
    return samples.load()["exercises"][0]


def test_health_and_samples():
    assert client.get("/health").json() == {"status": "ok"}
    assert [e["id"] for e in client.get("/api/samples").json()["exercises"]] == ["spray", "guess", "beacon", "into"]


def test_the_note_names_the_problem_and_the_changes(spray):
    body = {"exercise": spray.model_dump(), "changes": ["Use the answer that passes"]}
    note = client.post("/api/prove", json=body).json()["note"]
    assert "Not yet for learners" in note and "198.51.100.20" in note and "- Use the answer that passes" in note


@pytest.mark.parametrize("change", [
    {"table": "a; b"}, {"csv": ""}, {"solution": 5}, {"checker": {"runs_on": ["nowhere"]}}, {"solution": "x" * 5000},
])
def test_wrong_input_gets_one_plain_sentence(spray, change):
    r = client.post("/api/prove", json={"exercise": spray.model_dump() | change})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_a_huge_body_is_refused(spray):
    r = client.post("/api/prove", json={"exercise": spray.model_dump(), "changes": ["x" * 800_000]})
    assert r.status_code == 413


def test_visitors_do_not_see_each_other(spray):
    other = spray.model_copy(update={"title": "Mine"})
    with ThreadPoolExecutor(8) as pool:
        notes = list(pool.map(lambda e: client.post("/api/prove", json={"exercise": e.model_dump()}).json()["note"], [spray, other] * 8))
    assert all(("Mine" in n) == bool(i % 2) for i, n in enumerate(notes))


def test_model_answers_are_run_and_the_broken_ones_dropped(spray):
    reply = ('Sure! ```json\n[{"label": "Counts rows per account", "sql": "SELECT account FROM signins GROUP BY account"},'
             '{"label": "Typo", "sql": "SELEC ip FROM signins"}, {"label": "Same again", "sql": "' + " ".join(spray.solution.split())
             + '"}, 7]\n```')
    out = ai.suggest(spray, chat=lambda p: (reply, "test-model"))
    assert out["by"] == "model" and [a.label for a in out["answers"]] == ["Counts rows per account"]
    assert "test-model" in out["note"] and "2 dropped" in out["note"]


@pytest.mark.parametrize("chat", [
    lambda p: ("I cannot help", "m"), lambda p: ("[not json]", "m"), lambda p: ("[]", "m"),
    lambda p: (_ for _ in ()).throw(httpx.ConnectError("down")),
])
def test_without_a_usable_reply_the_rule_answers_and_says_so(spray, chat):
    out = ai.suggest(spray, chat=chat)
    assert out["by"] == "rule" and out["answers"] and "rule" in out["note"]


def test_a_dead_gateway_falls_back(spray, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/suggest", json={"exercise": spray.model_dump()}).json()
    assert r["by"] == "rule" and r["note"].startswith("The model did not answer")


@pytest.mark.parametrize("reply, by", [
    ('[{"label": "Counts rows per account", "sql": "SELECT account FROM signins GROUP BY account"}]', "model"),
    ("I cannot help", "rule"),
])
def test_a_slow_model_does_not_use_up_the_time_for_the_checks(spray, monkeypatch, reply, by):
    monkeypatch.setattr(prove, "SECONDS", 0.5)

    def slow(prompt):
        time.sleep(0.6)
        return reply, "test-model"
    assert ai.suggest(spray, chat=slow)["by"] == by


def test_a_check_that_waits_for_another_visitor_keeps_its_full_time(spray, monkeypatch):
    monkeypatch.setattr(prove, "SECONDS", 0.5)
    body = {"exercise": spray.model_dump()}
    with prove.ONE_AT_A_TIME, ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(client.post, "/api/prove", json=body)
        time.sleep(0.8)
        assert not waiting.done()
        prove.ONE_AT_A_TIME.release()
        code = waiting.result().status_code
        prove.ONE_AT_A_TIME.acquire()
    assert code == 200


def test_a_visitor_who_waits_too_long_is_told_to_try_again(spray, monkeypatch):
    monkeypatch.setattr(prove, "WAIT", 0.1)
    with prove.ONE_AT_A_TIME:
        r = client.post("/api/prove", json={"exercise": spray.model_dump()})
    assert r.status_code == 503 and "Try again" in r.json()["detail"]
