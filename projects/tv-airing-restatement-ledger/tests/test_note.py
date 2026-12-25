import asyncio
import json

import httpx
import pytest

from airledger import desk, note
from airledger.store import Store


@pytest.fixture
def facts():
    s = Store(":memory:")
    return note.facts(desk.view(s, desk.start(s)))


GOOD = ("The total was $21,780 and is now $21,190, $590 lower. The KVX4 log for Thu Oct 29, revision 2, moved a spot from L-201 "
        "(-$1,200) to L-202 (+$110). The L-101 rate changed (-$280), and one more L-101 spot was logged (+$780).")


def test_the_template_passes_its_own_check(facts):
    assert note.faults(note.template(facts), facts) == []


@pytest.mark.parametrize("text, words", [
    (GOOD, None),
    (GOOD.replace("$590", "$600"), "$600"),
    (GOOD.replace("one more", "99"), "99"),
    (GOOD.replace("L-202", "another line"), "left out L-202"),
    (GOOD.replace("is now $21,190, ", ""), "left out the new total"),
    ("", "empty"),
])
def test_a_note_with_a_wrong_or_missing_figure_is_thrown_away(facts, text, words):
    found = note.faults(text, facts)
    assert found == [] if words is None else words in " ".join(found)


@pytest.mark.parametrize("answer, source, why", [
    (GOOD, "model", "checked"),
    (GOOD.replace("$590", "$5,900"), "template", "$5,900"),
    (None, "template", "did not answer"),
])
def test_the_reader_is_told_who_wrote_the_note(facts, monkeypatch, answer, source, why):
    def gateway(request):
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})

    client = httpx.AsyncClient
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(note.httpx, "AsyncClient", lambda **k: client(transport=httpx.MockTransport(gateway), **k))
    got = asyncio.run(note.write(facts))
    assert got["source"] == source and why in got["why"]


def test_without_a_model_or_with_a_dead_one_the_template_answers(facts, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert asyncio.run(note.write(facts))["why"] == "No model is connected."
    for dead in ("http://127.0.0.1:9", "not a url", "http://[bad"):
        monkeypatch.setenv("LLM_GATEWAY_URL", dead)
        assert asyncio.run(note.write(facts))["source"] == "template"
    assert "$21,190" in json.dumps(facts)


def test_a_change_that_was_taken_back_is_not_told_to_the_client():
    s = Store(":memory:")
    w = desk.start(s)
    for i in range(4):
        desk.deliver_next(s, w, i)
    desk.send(s, w, s.last(w))
    f = note.facts(desk.view(s, w, 1))
    # The Sunday log took a $1,600 spot off L-402 and its conflict put it back.
    assert [(c["line"], c["amount"]) for c in f["changes"]] == [("L-201", "-$1,200"), ("L-202", "+$110"), ("L-101", "-$280"), ("L-101", "+$780")]
    assert "since version 1" in note.template(f) and "L-402" not in note.template(f)
    assert note.faults(note.template(f), f) == []


def test_two_revisions_of_one_log_become_one_change():
    s = Store(":memory:")
    w = desk.start(s)
    log = {"kind": "log", "station": "KVX4", "date": "2026-10-29", "revision": 3, "spots": [["15:40:20", "LARK30A"]]}
    desk.paste(s, w, json.dumps(log))
    f = note.facts(desk.view(s, w))
    assert next((c["line"], c["change"], c["amount"]) for c in f["changes"]) == ("L-201", "1 paid spot fewer", "-$1,200")
    assert "L-202" not in {c["line"] for c in f["changes"]}
