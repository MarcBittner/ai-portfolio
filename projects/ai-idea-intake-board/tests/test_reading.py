import json

from ideaboard import board, reading


def test_a_sentence_that_is_not_in_the_text_is_dropped():
    facts = [{"fact": "diagnosis", "sentence": "We read the diagnosis."},
             {"fact": "diagnosis", "sentence": "Invented sentence."},
             {"fact": "made_up_fact", "sentence": "We read the diagnosis."}]
    assert reading.verified(facts, "Hello. We read the diagnosis.") == facts[:1]


def test_text_against_form_is_marked_for_a_person():
    found = reading.contradictions([{"fact": "diagnosis", "sentence": "s"}], {"data": "business"})
    assert found[0]["says"] == "The text mentions a diagnosis, but the idea was filed as: no patient data."
    assert reading.contradictions([{"fact": "diagnosis", "sentence": "s"}], {"data": "deid"}) == []


def test_mark_does_not_change_the_decision():
    ideas = {i["id"]: i for i in board.build({}, [])["ideas"]}
    flagged = ideas["criteria-lookup"]
    assert flagged["contradictions"] and flagged["decision"]["pattern"] == "search"


def test_recorded_sentences_are_in_the_texts():
    for idea in board.SAMPLE:
        recorded = reading.recorded(idea["id"])
        assert recorded == reading.parse(json.loads(reading.RECORDED.read_text())[idea["id"]]["answer"])
        assert reading.verified(recorded, idea["text"]) == recorded


TEXT = "The tool reads the member's diagnosis. It would send a letter by itself."


def test_without_gateway_simple_word_rules_read(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = reading.read(TEXT)
    assert out["read_by"] == "simple word rules"
    assert {f["fact"] for f in out["facts"]} == {"diagnosis", "acts_alone"}


def test_gateway_answer_is_checked(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    answer = json.dumps({"facts": [{"fact": "diagnosis", "sentence": "The tool reads the member's diagnosis."},
                                   {"fact": "acts_alone", "sentence": "Not there."}]})
    out = reading.read(TEXT, chat=lambda prompt: (answer, "test model"))
    assert out["read_by"] == "a model (test model)" and len(out["facts"]) == 1


def test_gateway_failure_recovers_with_word_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")

    def broken(prompt):
        raise OSError("refused")

    for chat in (broken, lambda p: ("not json", "x"), lambda p: ('{"facts": 3}', "x"), lambda p: (None, "x")):
        assert reading.read(TEXT, chat=chat)["read_by"] == "simple word rules"
