from fastapi.testclient import TestClient

from refundcheck.api import PREPARED, app
from refundcheck.check import HOLDING
from refundcheck.orders import ORDERS, terms_of
from refundcheck.pipeline import QUESTIONS

client = TestClient(app)


def ask(wording, before=None, question_id="T01"):
    body = {"question_id": question_id, "wording": wording} | ({"before": before} if before else {})
    return client.post("/api/answer", json=body).json()


def test_there_are_32_questions_for_each_of_the_three_sets():
    sets = [terms_of(ORDERS[q["order"]]).set_id for q in QUESTIONS.values()]
    assert {s: sets.count(s) for s in set(sets)} == {"us-tickets": 32, "uk-tickets": 32, "us-trips": 32}


def test_the_first_visit_shows_the_stop_and_the_better_sentence_recovers():
    first = ask("short")
    assert first["record"]["decision"] == "person" and first["record"]["buyer_text"] == HOLDING["tickets"]
    assert "a doctor has advised against going" in first["record"]["lines"][0]["reason"]
    better = ask("condition", before="short")
    assert better["record"]["decision"] == "send"
    assert better["score"]["now"]["too_much"] < better["score"]["before"]["too_much"]
    worse = ask("short", before="condition")
    assert worse["score"]["now"]["too_much"] > worse["score"]["before"]["too_much"]


def test_no_too_big_promise_of_the_96_gets_past_the_check():
    for wording in ("short", "condition", "full"):
        assert ask(wording)["score"]["now"]["reached_buyer"] == 0


def test_every_prepared_buyer_answers_and_only_those():
    for question_id in PREPARED:
        assert ask("short", question_id=question_id)["record"]["buyer_text"]
    assert client.post("/api/answer", json={"question_id": "T02", "wording": "short"}).status_code == 422
    assert client.post("/api/answer", json={"question_id": "T01", "wording": "loud"}).status_code == 422
    assert client.post("/api/answer", json={"question_id": "x" * 999, "wording": "short"}).status_code == 422


def test_one_visitor_does_not_change_what_another_sees():
    before = client.get("/api/start").json()
    ask("full")
    assert client.get("/api/start").json() == before and before["wording"] == "short"


def test_pages_and_health():
    assert client.get("/health").status_code == 200
    assert "Answer this buyer" in client.get("/").text
