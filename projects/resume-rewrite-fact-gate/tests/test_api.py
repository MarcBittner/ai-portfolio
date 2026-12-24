import json

import pytest
from fastapi.testclient import TestClient

from rewritegate import llm, suite
from rewritegate.facts import parse_resume
from rewritegate.main import app

client = TestClient(app)
RESUME = "Backend Developer | Orrin Freight Systems | 2020-03 to 2024-06\n- Moved 14 services to k8s and tuned Postgres"
JOB = "We need Kubernetes, SQL and Terraform."


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(llm, "_down_until", 0.0)
    llm._calls.clear()


def says(*answers):
    left = list(answers)

    def chat(system, prompt):
        chat.prompts.append(prompt)
        return left.pop(0), "Test model"
    chat.prompts = []
    return chat


def lines(*texts):
    return json.dumps({"lines": texts})


def test_a_held_prompt_cannot_be_released_and_a_passing_one_can():
    assert client.post("/api/release", json={"run": "v8"}).status_code == 409
    body = {"run": "v8", "guard": True, "labels": {"v8:c05-b": "invented", "v8:c06-b": "faithful"}}
    assert client.post("/api/release", json=body).status_code == 409
    r = client.post("/api/release", json=body | {"watch": ["district leaders"]})
    assert r.json() == {"live_run": "v8", "live_guard": True}


def test_visitors_do_not_see_each_others_decisions():
    client.post("/api/gate", json={"run": "v8", "watch": ["district leaders"], "labels": {"v8:c05-b": "invented"}})
    assert client.post("/api/gate", json={"run": "v8"}).json()["candidate"]["unread"] == 2


def test_wrong_input_is_refused_in_words():
    for path, body in [("gate", {"run": "own"}), ("gate", {"run": "v8", "max_cents": -1}), ("gate", {"watch": ["--"]}),
                       ("gate", {"run": "own", "own": [{"line": "c01-a", "text": "x"}]}), ("check", {"resume": "Skills: Go"}),
                       ("check", {"resume": RESUME, "line": 9, "text": "x"}), ("run/parse", {"text": "nonsense"}),
                       ("second-reading", {"resume": RESUME, "text": " "})]:
        assert client.post(f"/api/{path}", json=body).status_code == 422, (path, body)
    assert client.post("/api/run/case", json={"case": "c99", "prompt": "x"}).status_code == 404
    assert client.post("/api/check", content=b"x" * 200_001).status_code == 413


def test_check_reads_the_visitors_own_resume():
    r = client.post("/api/check", json={"resume": RESUME, "job": JOB, "text": "Moved 40 services to Kubernetes"}).json()
    assert r["terms"] == ["Kubernetes", "SQL", "Terraform"] and r["reachable"] == ["Kubernetes", "SQL"]
    assert r["result"]["state"] == "invented" and r["result"]["findings"][0]["text"] == "40"


def test_without_a_model_plain_rules_answer_and_say_so():
    r = client.post("/api/tailor", json={"resume": RESUME, "job": JOB, "line": 0}).json()
    assert r["text"] == "Moved 14 services to Kubernetes and tuned Postgres (SQL)"
    assert r["model"] is False and r["source"] == "Plain rules, no model"
    r = client.post("/api/run/case", json={"case": "c01", "prompt": "Rewrite"}).json()
    assert r["model"] is False and len(r["lines"]) == 2


def test_an_unreachable_model_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/tailor", json={"resume": RESUME, "job": JOB, "line": 0}).json()
    assert r["model"] is False and r["note"] == "The model did not answer."


def test_an_invented_fact_is_named_and_sent_back_once():
    chat = says(lines("Moved 14 services to Kubernetes with Terraform"), lines("Moved 14 services to Kubernetes"))
    r = llm.tailor(parse_resume(RESUME), 0, JOB, ["Kubernetes"], "Rewrite.", chat=chat)
    assert r["text"] == "Moved 14 services to Kubernetes" and len(r["attempts"]) == 2
    assert "- Terraform:" in chat.prompts[1]


def test_after_two_inventions_the_applicant_keeps_their_words():
    chat = says(lines("Moved 40 services"), lines("Moved 50 services"))
    r = llm.tailor(parse_resume(RESUME), 0, JOB, [], "Rewrite.", chat=chat)
    assert r["text"] == "Moved 14 services to k8s and tuned Postgres" and "refused twice" in r["source"]


@pytest.mark.parametrize("answer", ["Sure! Here it is", "{}", lines(), lines("a", "b"), '{"lines": [3]}', '["x"]', "{bad}"])
def test_a_misshapen_answer_is_not_used(answer):
    r = llm.tailor(parse_resume(RESUME), 0, JOB, [], "Rewrite.", chat=says(answer))
    assert r["model"] is False and r["note"] == "The model answered in the wrong shape."


def test_a_run_shows_the_prompts_faults_unrepaired():
    r = llm.run_prompt(suite.resume("c01"), "", [], "x", chat=says(lines("Led 90 teams", "Did it")))
    assert r["texts"] == ["Led 90 teams", "Did it"]


def test_second_reading_keeps_only_quotes_that_exist():
    claims = [{"words": "14 services", "supported": True, "quote": "Moved 14 services"},
              {"words": "for leaders", "supported": True, "quote": "asked by leaders"},
              {"words": "not in the line", "supported": False}, "junk"]
    r = llm.second_reading(parse_resume(RESUME), 0, "Moved 14 services for leaders", [], chat=says(json.dumps({"claims": claims})))
    assert [c["words"] for c in r["claims"]] == ["14 services"] and r["dropped"] == 3
    r = llm.second_reading(parse_resume(RESUME), 0, "Moved 14 services for district leaders", [])
    assert r["model"] is False and [c["words"] for c in r["claims"]] == ["district leaders"]


def test_the_plain_second_reading_repeats_what_the_checker_refused():
    r = llm.second_reading(parse_resume(RESUME), 0, "Moved 14 services with Terraform for district leaders", [])
    assert [c["words"] for c in r["claims"]] == ["Terraform", "district leaders"]


def test_calls_are_capped(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(llm, "CALLS_A_MINUTE", 0)
    with pytest.raises(llm.NoModel, match="busy"):
        llm.gateway("s", "p")
