import httpx
import pytest

from swapdesk import marks

NOTE = "Discharge home planned for Friday. Needs two people to stand up. Ate well."


def answer(content, status=200):
    def reply(request):
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})
    return httpx.MockTransport(reply)


def spans(r):
    return [NOTE[a:b] for a, b in r["spans"]]


def test_without_a_model_fixed_words_are_marked():
    r = marks.mark(NOTE, "Safe to go home?", "", ["home", "stand"], None)
    assert r["by"] == "words"
    assert spans(r) == ["home", "stand"]


def test_a_word_is_a_whole_word():
    assert spans(marks.mark(NOTE, "q", "", ["the", "an"], None)) == []


GATE = marks.Gateway("http://model.test/v1", "", "m")


def test_the_model_marks_only_what_the_note_says():
    got = marks.mark(NOTE, "q", "", [], GATE, answer('{"quotes": ["Needs two people to stand up.", "Patient is safe at home."], "answer": "yes"}'))
    assert got["by"] == "model"
    assert spans(got) == ["Needs two people to stand up."]
    assert got["dropped"] == 1
    assert "answer" not in got


@pytest.mark.parametrize("transport", [
    answer("no json"), answer('{"quotes": ["Invented words here."]}'), answer("{}", 500), answer('{"quotes": 3}'), answer('["a"]'),
    httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("dead"))),
])
def test_a_model_that_fails_leaves_the_fixed_words(transport):
    r = marks.mark(NOTE, "q", "", ["home"], GATE, transport)
    assert r["by"] == "words"
    assert spans(r) == ["home"]
    assert r["why"]


def test_the_request_goes_to_the_chat_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1/")
    seen = {}

    def reply(request):
        seen["url"], seen["body"] = str(request.url), request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": '```json\n{"quotes": ["Ate well."]}\n```'}}]})

    assert spans(marks.mark(NOTE, "q", "", [], marks.gateway(), httpx.MockTransport(reply))) == ["Ate well."]
    assert seen["url"] == "http://model.test/v1/chat/completions"
    assert "Needs two people" in seen["body"]
