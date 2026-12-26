import copy
import http.client
import json

import pytest

from claimworker import reader, sample

CALL = sample.QUEUE[0]
ASKED = sample.transcript(CALL, ["odometer"])
UNREAD = next(c for c in sample.PAST if c["id"] == "past-4")


def as_model(turns, **changes):
    """What a model that reads the call correctly would send back."""
    r = reader.by_rules(turns)
    quotes = {f: q for f, q in r["quotes"].items() if r[f] is not None}
    data = {f: r[f] for f in reader.FIELDS} | {"quotes": quotes}
    data["labor_rate"] = r["labor_rate"] / 100
    data["lines"] = [{"part": x["part"], "hours": x["hours"], "price": x["price"] / 100, "quote": x["quote"]}
                     for x in r["lines"]]
    return copy.deepcopy(data) | changes


def read(turns, data):
    reader.CACHE.clear()
    return reader.read(turns, chat=lambda *_: (json.dumps(data), "test model"))


def test_rules_read_the_call_with_the_words_that_prove_it():
    r = reader.by_rules(ASKED)
    assert (r["contract"], r["vin8"], r["odometer"], r["labor_rate"]) == ("VSC-20418", "K5204418", 98412, 16500)
    assert "98,412" in r["quotes"]["odometer"]
    assert [x["part"] for x in r["lines"]] == ["water_pump", "timing_belt", "brake_pads"]


def test_rough_number_is_kept_as_a_quote_but_not_as_a_value():
    r = reader.by_rules(sample.transcript(CALL, []))
    assert r["odometer"] is None and "98,000" in r["quotes"]["odometer"]


def test_priced_line_with_an_unknown_part_is_not_dropped():
    assert [x["part"] for x in reader.by_rules(UNREAD["turns"])["lines"]] == [None]


def test_correct_model_reading_is_used():
    r = read(ASKED, as_model(ASKED))
    assert r["source"] == "model" and r["reading"]["odometer"] == 98412


@pytest.mark.parametrize("change", [
    {"odometer": 88412},
    {"contract": "VSC-99999"},
    {"work_started": True},
    {"cause": "sludge"},
    {"labor_rate": None},
    {"lines": []},
    {"quotes": {}},
    {"lines": "none"},
    {"odometer": "NaN"},
])
def test_model_reading_that_does_not_match_the_call_is_dropped(change):
    r = read(ASKED, as_model(ASKED, **change))
    assert r["source"] == "rules" and r["note"].startswith("Model reading rejected")
    assert r["reading"] == reader.by_rules(ASKED)


def test_model_may_not_turn_a_rough_mileage_into_a_number():
    turns = sample.transcript(CALL, [])
    data = as_model(turns, odometer=98000)
    data["quotes"]["odometer"] = "98,000"
    assert read(turns, data)["source"] == "rules"


def test_model_may_not_swap_a_part_or_a_price():
    for change in ({"part": "engine"}, {"price": 999.0}, {"hours": 9.0}):
        data = as_model(ASKED)
        data["lines"][2] |= change
        assert read(ASKED, data)["source"] == "rules"


def test_part_the_shop_never_named_is_marked_as_inferred():
    turns = UNREAD["turns"]
    data = as_model(turns, odometer=84250)
    data["quotes"]["odometer"] = "She is sitting at 84,250."
    data["lines"][0]["part"] = "water_pump"
    r = read(turns, data)
    assert r["source"] == "model" and r["reading"]["lines"][0]["inferred"]


@pytest.mark.parametrize("failure", [OSError("down"), KeyError("choices"), RuntimeError("offline")])
def test_model_failure_falls_back_to_rules(failure):
    def down(*_):
        raise failure

    reader.CACHE.clear()
    r = reader.read(ASKED, chat=down)
    assert (r["source"], r["note"]) == ("rules", "Model unavailable")


def test_reply_that_is_not_json_falls_back():
    reader.CACHE.clear()
    assert reader.read(ASKED, chat=lambda *_: ("[1, 2]", "m"))["source"] == "rules"
    assert reader.read(ASKED, chat=lambda *_: ("sorry", "m"))["source"] == "rules"


def test_a_broken_answer_from_the_gateway_falls_back(monkeypatch):
    def broken(*_):
        raise http.client.IncompleteRead(b"")

    reader.CACHE.clear()
    assert reader.read(ASKED, chat=broken)["note"] == "Model unavailable"


def test_a_dead_gateway_is_not_waited_for_on_every_press(monkeypatch):
    tried = []

    def dead(*_, **__):
        tried.append(1)
        raise TimeoutError

    reader.CACHE.clear()
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(reader.urllib.request, "urlopen", dead)
    monkeypatch.setattr(reader, "down_until", 0.0)
    assert [reader.read(ASKED)["note"] for _ in range(3)] == ["Model unavailable"] * 3
    assert len(tried) == 1
    monkeypatch.setattr(reader, "down_until", 0.0)
    reader.read(ASKED)
    assert len(tried) == 2
