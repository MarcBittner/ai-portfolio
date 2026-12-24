import http.client
import json

from signalchain import reader

NOTE = "A representative for the owner asked what a six-storey residential building would need."
BRIEF_CTX = {"score": 78, "citable": {"R3", "R5"}, "parcels": {"14": ["14 quarry st"]}}
GOOD = "14 Quarry Street scores 78 out of 100. The lot was listed [R3] and then bought by a company [R5]."


def test_a_sound_brief_passes():
    assert reader.brief_problems(GOOD, **BRIEF_CTX) == []


def test_a_brief_may_not_leak_private_events_overclaim_or_invent():
    for bad, word in [
        (GOOD + " The couple divorced last year.", "private"),
        (GOOD + " Heirs are selling.", "private"),
        (GOOD + " A tower will be built.", "certain"),
        (GOOD.replace("78", "95"), "score"),
        (GOOD.replace("[R5]", "[R9]"), "R9"),
        ("14 Quarry Street scores 78 out of 100.", "cites no record"),
        (GOOD + " See also 40 Harbor Row.", "40 Harbor Row"),
    ]:
        assert any(word in p for p in reader.brief_problems(bad, **BRIEF_CTX)), bad


def test_a_brief_has_to_state_its_score():
    unstated = GOOD.replace("scores 78 out of 100", "looks promising")
    assert any("does not state the score" in p.lower() for p in reader.brief_problems(unstated, **BRIEF_CTX))
    assert any("different score" in p for p in reader.brief_problems(GOOD + " A score of 95.", **BRIEF_CTX))


def test_careful_words_are_not_mistaken_for_private_or_certain_ones():
    for fine in (" Two separate companies bought the lots.", " Nothing is confirmed.", " This is not certain."):
        assert reader.brief_problems(GOOD + fine, **BRIEF_CTX) == [], fine
    for bad in (" The owners separated.", " It is going to be built.", " The project is confirmed."):
        assert reader.brief_problems(GOOD + bad, **BRIEF_CTX), bad


def test_a_brief_has_to_admit_that_internal_records_count():
    assert any("internal" in p for p in reader.brief_problems(GOOD, **BRIEF_CTX, internal=True))
    assert reader.brief_problems(f"{GOOD} {reader.INTERNAL}", **BRIEF_CTX, internal=True) == []


def test_a_gateway_that_answers_with_garbage_counts_as_unavailable(monkeypatch):
    def garbage(*_, **__):
        raise http.client.BadStatusLine("garbage")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(reader.urllib.request, "urlopen", garbage)
    assert reader.read_note(NOTE)["source"] == reader.RULES


def answer(kind, quote):
    return lambda *_: (json.dumps({"kind": kind, "quote": quote}), "test model")


def test_a_note_is_read_by_the_model_only_when_it_quotes_the_note():
    got = reader.read_note(NOTE, chat=answer("preapplication", "six-storey residential building"))
    assert got["kind"] == "preapplication" and got["source"] == "test model"
    for chat in (answer("preapplication", "a tower of forty floors"), answer("protected", "six-storey")):
        got = reader.read_note(NOTE, chat=chat)
        assert got["kind"] == "preapplication" and got["source"] == reader.RULES and got["why_not_model"]


def test_without_a_model_or_when_it_fails_the_rules_answer(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert reader.read_note(NOTE)["source"] == reader.RULES

    def down(*_):
        raise OSError("timed out")

    assert reader.read_note(NOTE, chat=down)["why_not_model"] == "Model unavailable"
    fallback = reader.write_brief("prompt", GOOD, chat=down, **BRIEF_CTX)
    assert fallback["text"] == GOOD and fallback["source"] == reader.RULES


def test_a_model_brief_that_fails_the_check_is_replaced():
    bad = lambda *_: (GOOD + " The owners divorced.", "test model")
    got = reader.write_brief("prompt", GOOD, chat=bad, **BRIEF_CTX)
    assert got["source"] == reader.RULES and "private" in got["why_not_model"]
    ok = reader.write_brief("prompt", "template", chat=lambda *_: (GOOD, "test model"), **BRIEF_CTX)
    assert ok["text"] == GOOD and ok["source"] == "test model"
