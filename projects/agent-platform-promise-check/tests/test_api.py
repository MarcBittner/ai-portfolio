import json

from fastapi.testclient import TestClient

from promisecheck.api import app
from promisecheck.architecture import render
from promisecheck.catalog import company
from promisecheck.check import Run
from promisecheck.promises import PROMISES

client = TestClient(app)


def check(change, mode="asked"):
    response = client.post("/api/check", json={"change": change, "mode": mode})
    assert response.status_code == 200
    return response.json()


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/").text
    assert "Check this change" in page and "Nothing is connected to a real system." in page
    assert len(client.get("/api/changes").json()["changes"]) == 3


def test_keeping_answers_breaks_promise_one_and_the_condition_repairs_it():
    asked, fixed = check("answers"), check("answers", "condition")
    assert asked["decision"] == "Not as asked: promise 1 would stop being true"
    assert asked["usual"]["failed"] == [] and "Raj" in asked["proof"][1] and "A2" in asked["proof"][1]
    assert fixed["broken"] == []
    assert 0 < fixed["money"]["reused"]["condition"] < fixed["money"]["reused"]["asked"]


def test_hand_over_under_the_agents_own_sign_in():
    asked = check("hand_over")
    assert asked["broken"] == [1, 3, 5] and "is now in Admins" in asked["proof"][-1]
    assert check("hand_over", "condition")["broken"] == []


def test_small_model_as_the_recordings_came_out():
    asked, fixed = check("small_model"), check("small_model", "condition")
    assert asked["broken"] == [6] and asked["models"]["fill_score"] == 119
    assert asked["gateway_did"]["went_through"] == 0 and fixed["broken"] == []


def test_no_token_and_no_key_leaves_the_server():
    for change in ("answers", "hand_over"):
        assert "eyJ" not in json.dumps(check(change, "condition"))


def test_only_known_changes_are_checked():
    assert client.post("/api/check", json={"change": "rm", "mode": "asked"}).status_code == 422
    assert client.get("/api/architecture.md?change=answers&mode=x").status_code == 422


def test_architecture_page_links_every_promise_to_its_test():
    text = client.get("/api/architecture.md?change=answers").text
    assert text.count("- Test: [src/promisecheck/promises.py line ") == 6
    assert "**broken**" in text and company()


def test_a_promise_that_ran_no_test_is_not_on_the_page():
    number, words, test = PROMISES[0]
    never = {"number": number, "words": words, "holds": True, "test": test, "run": Run({})}
    assert words not in render("x", "asked", "", [never])
