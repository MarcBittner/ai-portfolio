import json

import httpx
import pytest
from conftest import NET

from notepin import model
from notepin.shapes import Settings
from notepin.solver import decide

TEXT = "Culvert out on the left bank, 300 yards below the Mill Road bridge, over toward Ferry crossing"


def kinds(reading):
    return {c.kind: c.source for c in reading.clauses}


def combined(*facts, text=TEXT, status="washed out"):
    return model.combine(NET, text, {"status": status, "facts": list(facts)})


def test_a_fact_both_readers_found_is_marked_so():
    got = combined({"fact": "bank", "quote": "left bank", "side": "left", "water": "Long River"},
                   {"fact": "distance", "quote": "300 yards below the Mill Road bridge", "amount": 300, "unit": "yards", "from": "B-1"})
    assert kinds(got) == {"type": "rules", "bank": "both", "distance": "both", "direction": "rules"}


@pytest.mark.parametrize("raw, why", [
    ({"fact": "road", "quote": "on Levee Road", "road": "Levee Road"}, "those words are not in the note"),
    ({"fact": "road", "quote": "left bank", "road": "Levee Road"}, "its words do not name Levee Road"),
    ({"fact": "marker", "quote": "Culvert out", "asset": "C-2"}, "its words do not say “C-2”"),
    ({"fact": "distance", "quote": "300 yards below the Mill Road bridge", "amount": 300, "unit": "feet", "from": "B-1"},
     "its words do not say 300 feet"),
    ({"fact": "distance", "quote": "300 yards below the Mill Road bridge", "amount": 300, "unit": "yards", "from": "B-7"},
     "is not on this map"),
    ({"fact": "bank", "quote": "left bank", "side": "right", "water": "Long River"}, "its words do not say “right”"),
    ({"fact": "marker", "asset": "C-2"}, "it came without the crew's words"),
    ({"fact": "guess", "quote": "left bank"}, "not a sort of fact"),
    ("nonsense", "it came without the crew's words"),
])
def test_a_fact_the_words_do_not_back_is_not_used(raw, why):
    got = combined(raw)
    assert "model" not in kinds(got).values() and "both" not in kinds(got).values()
    assert why in got.ignored[-1]


def test_the_model_may_not_choose_between_two_bridges_for_the_crew():
    got = combined({"fact": "near", "quote": "by the bridge", "to": "B-1"}, text="pipe by the bridge")
    assert "its words do not name Mill Road bridge" in got.ignored[-1]


def test_when_the_readers_differ_the_fact_is_left_out_and_the_crew_is_asked():
    text = "Culvert out, 300 metres downstream of the Mill Road bridge, left bank not right bank I think"
    got = combined({"fact": "bank", "quote": "right bank", "side": "right", "water": "Long River"}, text=text)
    assert "bank" not in kinds(got)
    assert "read it differently" in got.ignored[-1]
    out = decide(NET, got, None, Settings())
    assert out["state"] == "ask" and set(out["could"]) == {"C-2", "C-11"}


def test_the_model_finds_what_the_rules_cannot():
    text = "culvert's out, go past the Mill Road bridge heading north and it is the second pipe"
    got = combined({"fact": "count", "quote": "past the Mill Road bridge heading north and it is the second pipe", "n": 2,
                    "kind": "culvert", "way": "north", "from": "B-1"}, text=text)
    assert kinds(got)["ordinal"] == "model"


def test_the_model_cannot_settle_what_the_crew_left_open():
    text = "Culvert out, 200 to 300 yards downstream of the Mill Road bridge, left or right bank."
    got = combined({"fact": "bank", "quote": "right bank", "side": "right"},
                   {"fact": "distance", "quote": "300 yards downstream of the Mill Road bridge", "amount": 300, "unit": "yards", "from": "B-1"},
                   {"fact": "direction", "quote": "downstream of the Mill Road bridge", "way": "downstream", "from": "B-1"}, text=text)
    assert set(kinds(got)) == {"type", "direction"}


@pytest.mark.parametrize("raw", [{}, {"facts": None}, {"facts": {}}, {"facts": [None, 3, []]}, {"status": 4, "facts": []},
                                 {"facts": [{"fact": ["x"], "quote": "left bank"}]},
                                 {"facts": [{"fact": "distance", "quote": "300 yards", "amount": 1e400, "unit": None}]},
                                 {"facts": [{"fact": "near", "quote": "left bank", "to": ["B-1"]}]}])
def test_a_misshapen_reply_leaves_the_rules_in_charge(raw):
    got = model.combine(NET, TEXT, raw)
    assert {"bank", "distance", "direction"} <= set(kinds(got))


@pytest.fixture
def gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(model, "_asleep_until", 0.0)
    calls = []

    def use(answer):
        def post(url, **kw):
            calls.append((url, kw))
            if isinstance(answer, Exception):
                raise answer
            return httpx.Response(answer[0], json=answer[1], request=httpx.Request("POST", url))
        monkeypatch.setattr(model.httpx, "post", post)
        return calls
    return use


def test_a_dead_gateway_falls_back_says_so_and_is_left_alone(gateway):
    calls = gateway(httpx.ConnectError("refused"))
    first, second = model.read_note(NET, TEXT), model.read_note(NET, TEXT)
    assert first.reader == "rules" and "cannot be reached" in first.why
    assert "a moment ago" in second.why and len(calls) == 1


@pytest.mark.parametrize("answer, why", [
    ((500, {}), "answered 500"), ((200, {"choices": []}), "not in the form"),
    ((200, {"choices": [{"message": {"content": "sorry"}}]}), "not in the form"),
    ((200, []), "not in the form"), (httpx.ReadTimeout("slow"), "took too long")])
def test_each_way_to_fail_is_named(gateway, answer, why):
    gateway(answer)
    assert why in model.read_note(NET, TEXT).why


def test_a_good_reply_is_used_and_named(gateway):
    facts = {"status": "washed out", "facts": [{"fact": "bank", "quote": "left bank", "side": "left"}]}
    calls = gateway((200, {"model": "m-1", "choices": [{"message": {"content": "```json\n" + json.dumps(facts) + "\n```"}}]}))
    got = model.read_note(NET, TEXT)
    assert got.reader == "model" and got.label == "m-1" and kinds(got)["bank"] == "both"
    assert calls[0][0] == "http://gateway.test/v1/chat/completions"


def test_without_an_address_the_rules_read(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert model.read_note(NET, TEXT).why == "No model is connected."
