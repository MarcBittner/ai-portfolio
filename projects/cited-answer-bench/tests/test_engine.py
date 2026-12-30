from fastapi.testclient import TestClient

from citedbench import engine
from citedbench.api import app

client = TestClient(app)


def test_answer_quotes_its_source_and_reads_prices_from_the_table():
    claims = client.get("/api/ask", params={"q": "What is the fee for sending LMN, and what is the price of HRB?"}).json()["claims"]
    fee, price = claims
    assert fee["text"] == "Every transfer pays a flat charge of 0.02 LMN." == fee["document"][fee["sentence"]]
    assert fee["source"].startswith("lumen-fees") and fee["grounded"]
    assert "$6.1" in price["text"]


def test_second_search_rewrites_the_question():
    result = engine.answer("When is my Lumen payment irreversible?")
    assert result["searches"] == 2
    assert result["claims"][0]["text"].startswith("A transfer counts as final")


def test_no_source_means_no_answer():
    for question in ("Who is the CEO of Harbor?", "How do I make pancakes?"):
        claim = engine.answer(question)["claims"][0]
        assert claim["source"] is None and not claim["grounded"]


def test_drift_alarm_names_the_questions_that_broke():
    report = client.get("/api/drift", params={"size": 1}).json()
    assert report["alarm"] and len(report["lost"]) >= 2
    assert report["after"]["first"] < report["before"]["first"]
    same = engine.evaluate(1, 2)
    assert same["questions"] == 32 and same["rates"]["hybrid"]["first"] <= same["rates"]["hybrid"]["top3"]


def test_bad_input_is_refused():
    assert client.get("/api/ask", params={"q": "x" * 301}).status_code == 422
    assert client.get("/api/eval", params={"size": 9}).status_code == 422


def test_a_question_about_price_feeds_goes_to_the_documents():
    claim = engine.answer("What happens if Harbor price feeds disagree?")["claims"][0]
    assert claim["source"].startswith("harbor-risk")
