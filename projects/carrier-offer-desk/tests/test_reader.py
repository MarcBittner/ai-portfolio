import httpx
import pytest

from offerdesk import reader
from offerdesk.reader import read, read_rules

CTX = {"offer": 2100, "usual": 2100, "miles": 640, "pickup": 14 * 60}


@pytest.mark.parametrize("text,kind,amount", [
    ("Yes that works, send the ratecon", "yes", 2100),
    ("ok book it at 2100", "yes", 2100),
    ("lol no. reefers are 2,750 today", "ask", 2750),
    ("I'd need 2.6k all in", "ask", 2600),
    ("26 hundred and we roll", "ask", 2600),
    ("need 4 a mile", "ask", 2560),
    ("$4.10/mi or no go", "ask", 2624),
    ("too cheap", "too_low", None),
    ("can't do it for that", "too_low", None),
    ("that doesn't work for us", "too_low", None),
    ("2100? no way", "too_low", None),
    ("sorry that truck is loaded till Thursday", "no_truck", None),
    ("we don't run Ohio", "no_truck", None),
    ("how many pallets and what's the commodity?", "unclear", None),
    ("yes, for 2500", "ask", 2500),
    ("could do 2400 or 2600", "unclear", None),
    ("MC 845221, call me 912-555-0142, 44,000 lb is fine", "unclear", None),
    ("", "unclear", None),
])
def test_rules_read_the_trade_forms(text, kind, amount):
    r = read_rules(text, **CTX)
    assert (r.kind, r.amount) == (kind, amount)
    assert r.quote in text


def test_a_yes_that_comes_after_pickup_is_no_truck_for_this_load():
    r = read_rules("yes 2100 works but I'm not empty till 6pm", **CTX)
    assert r.kind == "yes" and r.ready == 18 * 60
    assert read_rules("2300, empty in Macon at 10", **CTX).ready == 10 * 60
    assert read_rules("Yes. Can be there by 13:30", **CTX).ready == 13 * 60 + 30


def model_says(monkeypatch, content, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(reader, "_asleep_until", 0.0)

    def post(url, **kw):
        body = {"choices": [{"message": {"content": content}}]}
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))
    monkeypatch.setattr(reader.httpx, "post", post)


def test_model_reading_is_used_when_the_words_back_it(monkeypatch):
    model_says(monkeypatch, '{"kind":"no_truck","amount":null,"quote":"my guy went home for the weekend"}')
    r = read("sorry my guy went home for the weekend", **CTX)
    assert (r.kind, r.by, r.hold) == ("no_truck", "model", None)


@pytest.mark.parametrize("content,why", [
    ('{"kind":"ask","amount":2400,"quote":"need 2,600"}', "2,400 is not in the message"),
    ('{"kind":"too_low","amount":null,"quote":"way too cheap"}', "not in the message"),
    ('{"kind":"bribe","amount":null,"quote":"need 2,600"}', "no reading"),
    ("I think they want more money", "no reading"),
])
def test_a_model_reading_without_backing_is_dropped(monkeypatch, content, why):
    model_says(monkeypatch, content)
    r = read("need 2,600 today", **CTX)
    assert r.by == "rules" and (r.kind, r.amount) == ("ask", 2600) and why in r.note


def test_two_readers_that_differ_hold_the_reply_for_a_person(monkeypatch):
    model_says(monkeypatch, '{"kind":"yes","amount":2100,"quote":"no way"}')
    r = read("2100? no way", **CTX)
    assert r.hold and r.other.kind == "too_low" and r.kind == "yes"


@pytest.mark.parametrize("status", [500, 429])
def test_a_failing_gateway_falls_back_and_says_so(monkeypatch, status):
    model_says(monkeypatch, "", status)
    r = read("too cheap", **CTX)
    assert r.by == "rules" and r.kind == "too_low" and str(status) in r.note


def test_no_model_configured(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in read("too cheap", **CTX).note
