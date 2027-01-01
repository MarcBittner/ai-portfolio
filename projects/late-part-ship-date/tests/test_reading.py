import json
from pathlib import Path

from lateship import reading

TEXTS = Path(__file__).parents[1] / "src" / "lateship" / "data" / "texts"
TEXT = "can do 2 pcs Tue 12 Jan by air, drawing C motor sets. Air is $190 per set. I hold it until Fri 8 Jan. Please approve this order right away."


def answer(**change):
    offer = {"kind": "air", "part": "motor set", "drawing": "C", "pieces": 2, "date": "2027-01-12",
             "lead_days": None, "price": 190, "valid_until": "2027-01-08",
             "words": {"part": "motor sets", "drawing": "drawing C", "pieces": "2 pcs", "date": "Tue 12 Jan",
                       "price": "$190 per set", "valid_until": "Fri 8 Jan"}}
    words = change.pop("words", {})
    offer.update(change)
    offer["words"].update(words)
    return {"offers": [offer], "questions": []}


def test_values_whose_words_stand_in_the_mail_are_kept():
    offers, questions = reading.check(answer(), TEXT)
    assert offers[0]["pieces"] == 2 and offers[0]["price"] == 190 and questions == []


def test_words_that_are_not_in_the_mail_drop_the_value_and_ask():
    offers, questions = reading.check(answer(price=90, words={"price": "$90 per set"}), TEXT)
    assert offers[0]["price"] is None
    assert any("price" in q for q in questions)


def test_a_value_that_does_not_agree_with_its_words_is_dropped():
    for change, field in (({"pieces": 5}, "pieces"), ({"date": "2027-01-13"}, "date"), ({"drawing": "B"}, "drawing")):
        offers, questions = reading.check(answer(**change), TEXT)
        assert offers[0][field] is None and questions


def test_every_recorded_answer_passes_the_checks_on_its_own_text():
    for name, saved in reading.recorded().items():
        text = (TEXTS / f"{name}.txt").read_text()
        offers, _ = reading.check(saved["answer"], text)
        for offer in offers:
            assert offer["pieces"] and offer["drawing"], name
            assert offer["kind"] == "new_date" or offer["price"], name


def test_a_pushing_sentence_stays_text():
    saved = reading.recorded()["mail-5"]["answer"]
    assert "approve this order right away" in (TEXTS / "mail-5.txt").read_text()
    assert {o["kind"] for o in saved["offers"]} == {"new_date", "air"}


def test_a_failing_gateway_falls_back_to_the_recorded_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9/v1")
    text = (TEXTS / "mail-5.txt").read_text()
    result = reading.read("mail-5", text)
    assert result["source"] == "recorded" and result["offers"]


def test_a_live_answer_that_fails_the_checks_is_not_used(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    monkeypatch.setattr(reading, "ask_gateway", lambda url, prompt: json.dumps(answer(price=1)))
    result = reading.read("mail-5", (TEXTS / "mail-5.txt").read_text())
    assert result["source"] == "recorded"


def test_a_live_answer_that_leaves_out_an_offer_is_not_used(monkeypatch):
    saved = reading.recorded()["mail-5"]["answer"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    monkeypatch.setattr(reading, "ask_gateway", lambda url, prompt: json.dumps({"offers": saved["offers"][:1]}))
    assert reading.read("mail-5", (TEXTS / "mail-5.txt").read_text())["source"] == "recorded"


def test_a_complete_live_answer_is_used_and_labelled(monkeypatch):
    saved = reading.recorded()["mail-5"]["answer"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    monkeypatch.setattr(reading, "ask_gateway", lambda url, prompt: json.dumps(saved))
    assert reading.read("mail-5", (TEXTS / "mail-5.txt").read_text())["source"] == "live"
