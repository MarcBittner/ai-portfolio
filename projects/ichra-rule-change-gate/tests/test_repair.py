import httpx
import pytest
from fastapi.testclient import TestClient

from rulegate import repair as r
from rulegate.main import app

MODULE = "export function quoteMonth(person, plan, tables) { return {}; }"
client = TestClient(app)
ASK = {"code": MODULE, "intent": "Add a safe harbor", "problems": ["Share is $1.00 over"]}


def ask(chat, budget=None):
    return r.repair(MODULE, "intent", ["a problem"], budget or r.Budget(), chat)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_without_a_gateway_the_answer_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got = client.post("/api/repair", json=ASK)
    assert got.status_code == 200
    assert got.json() == {"source": "rules", "reason": "No model is connected."}


def test_module_is_taken_out_of_a_fenced_reply():
    got = ask(lambda s, p: (f"Here you go:\n```ts\n{MODULE}\n```\nDone.", "m"))
    assert got == {"source": "model", "label": "m", "code": MODULE + "\n"}


def test_the_model_sees_the_problem_and_the_code():
    seen = []
    ask(lambda s, p: (seen.append(p) or MODULE, "m"))
    assert "a problem" in seen[0] and MODULE in seen[0]


@pytest.mark.parametrize("reply", ["Sorry, I cannot.", "export function other() {}", "export function quoteMonth() {}" + " " * 5 + "x" * 20_000])
def test_a_reply_that_is_not_the_module_is_refused(reply):
    assert ask(lambda s, p: (reply, "m"))["source"] == "rules"


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), RuntimeError("offline"), KeyError("choices"), ValueError("json")])
def test_a_model_that_fails_is_not_an_error_for_the_reader(error):
    def chat(system, prompt):
        raise error

    assert ask(chat) == {"source": "rules", "reason": "The model did not answer."}


def test_an_unreachable_gateway_is_not_an_error_either(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = client.post("/api/repair", json=ASK)
    assert (got.status_code, got.json()["source"]) == (200, "rules")


def test_an_empty_model_reply_is_refused():
    assert ask(lambda s, p: (None, "m"))["source"] == "rules"


def test_calls_are_limited_and_come_back(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(r.time, "monotonic", lambda: now[0])
    budget = r.Budget(per_minute=2)
    chat = lambda s, p: (MODULE, "m")
    assert [ask(chat, budget)["source"] for _ in range(3)] == ["model", "model", "rules"]
    now[0] = 61.0
    assert ask(chat, budget)["source"] == "model"


def test_oversized_input_is_refused():
    assert client.post("/api/repair", json={**ASK, "code": "x" * 20_000}).status_code == 422
    assert client.post("/api/repair", json={**ASK, "problems": ["x" * 500]}).status_code == 422


def test_an_unknown_address_leads_back_to_the_page():
    got = client.get("/nothing/here", follow_redirects=False)
    assert (got.status_code, got.headers["location"]) == (307, "/")
    assert client.get("/api/nothing").status_code == 404
