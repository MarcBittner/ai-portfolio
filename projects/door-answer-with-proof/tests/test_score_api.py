"""The four counts, the recorded answers behind every choice on the page, and the API with and without a model."""
import itertools
import json

import pytest
from fastapi.testclient import TestClient

from doorproof import answer, prompt
from doorproof.api import QUESTIONS, TESTS, app
from doorproof.score import outcome, score

client = TestClient(app)
RATING = QUESTIONS["rating"]


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("gold,got,expected", [
    ("yes", "yes", "right"), ("no", "yes", "wrong"), ("yes", "cannot_tell", "wrongly_not_answered"),
    ("cannot_tell", "cannot_tell", "rightly_not_answered"), ("cannot_tell", "no", "wrong"),
])
def test_outcome(gold, got, expected):
    assert outcome(gold, got) == expected


def test_every_count_comes_from_all_forty_questions():
    result = score(TESTS, answer.RECORDED["answers"])
    assert result["questions"] == 40 and result["without_evidence"] == 10
    assert sum(result[k] for k in ("right", "wrong", "rightly_not_answered", "wrongly_not_answered")) == 40
    assert 0 <= result["boxes_over_half"] <= result["boxes"]
    assert 0 <= result["mean_overlap"] <= 1


def test_every_set_of_evidence_the_page_offers_has_a_recorded_answer():
    for q in QUESTIONS.values():
        for n in range(1, len(q["evidence"]) + 1):
            for chosen in itertools.combinations(q["evidence"], n):
                assert prompt.key(q["text"], list(chosen)) in answer.RECORDED["answers"]


def ask(question, evidence):
    return client.post("/api/ask", json={"question": question, "evidence": evidence})


def test_the_headline_question_and_the_change_a_visitor_makes():
    full = ask("rating", RATING["evidence"]).json()
    assert full["verdict"] == "no" and full["struck"] == 0 and full["source"] == "recorded"
    less = ask("rating", [s for s in RATING["evidence"] if s != "stair_label"]).json()
    assert less["verdict"] == "cannot_tell" and less["missing"]


def test_nothing_ticked_is_not_answered_and_no_model_is_claimed():
    body = ask("rating", []).json()
    assert body["verdict"] == "cannot_tell" and body["source"] == "rule"


@pytest.mark.parametrize("question,evidence", [
    ("nothing", []), ("rating", ["elec_door"]), ("rating", ["x" * 500]), ("rating", ["spec"] * 9),
])
def test_what_the_page_cannot_send_is_refused(question, evidence):
    assert ask(question, evidence).status_code in (404, 422)


def test_a_live_model_answers_and_is_checked_like_a_recorded_one(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    made_up = {"verdict": "yes", "statements": [{"text": "All good.", "proofs": []}], "missing": ""}
    monkeypatch.setattr(answer, "gateway", lambda parts: (json.dumps(made_up), "a test model"))
    body = ask("rating", RATING["evidence"]).json()
    assert body["source"] == "live" and body["model"] == "a test model"
    assert body["verdict"] == "cannot_tell" and body["struck"] == 1


@pytest.mark.parametrize("failure", [OSError("down"), KeyError("choices"), ValueError("not json")])
def test_a_failing_gateway_falls_back_to_the_recorded_answer_and_says_so(monkeypatch, failure):
    def broken(parts):
        raise failure

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(answer, "gateway", broken)
    body = ask("rating", RATING["evidence"]).json()
    assert body["source"] == "recorded" and body["verdict"] == "no" and body["note"]


def test_page_health_pictures_and_floor():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/evidence/plan.png").headers["content-type"] == "image/png"
    floor = client.get("/api/floor").json()
    assert len(floor["questions"]) == 8 and floor["sources"]["plan"]["width"] == 1000
    assert client.get("/api/test-set").json()["score"]["questions"] == 40
