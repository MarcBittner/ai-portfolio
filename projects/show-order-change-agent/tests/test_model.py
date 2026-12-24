"""The model loop, with a scripted model."""
import json

import httpx

from showchange import model, sample

WORLD = sample.seed()
EMAIL = WORLD.request("R1").text
ORDER = WORLD.orders["SO-4118"]
GOOD = [{"op": "add", "item": "PRF7", "qty": 16, "quote": "add 16 Orrin 700 profiles"},
        {"op": "remove", "item": "BEM3", "qty": 8, "quote": "drop 8 of the Kestrel beams"}]


def call(name, **args):
    return {"choices": [{"message": {"content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}}],
        "usage": {"total_tokens": 100}, "x_label": "test model"}


def scripted(*replies):
    seen, left = [], list(replies)

    def ask(messages, visitor, timeout):
        seen.append([m["content"] for m in messages])
        r = left.pop(0) if left else replies[-1]
        if isinstance(r, Exception):
            raise r
        return r
    return ask, seen


def test_look_up_then_submit():
    ask, seen = scripted(call("look_up", words="Orrin profiles"), call("submit", changes=GOOD))
    r = model.read(EMAIL, ORDER, ask=ask)
    assert (r.by, r.label, r.tokens, len(r.changes)) == ("model", "test model", 200, 2)
    assert "PRF7" in seen[1][-1]


def test_a_wrong_number_is_sent_back_and_repaired():
    wrong = [GOOD[0] | {"qty": 61}, GOOD[1]]
    ask, seen = scripted(call("submit", changes=wrong), call("submit", changes=GOOD))
    r = model.read(EMAIL, ORDER, ask=ask)
    assert r.by == "model" and r.changes[0].qty == 16
    assert "the number 61 is not in the quote" in seen[1][-1]


def test_a_forgotten_change_is_named_once_and_then_shown_to_a_person():
    ask, seen = scripted(call("submit", changes=GOOD[:1]))
    r = model.read(EMAIL, ORDER, ask=ask)
    assert "“8”" in seen[1][-1]
    assert r.by == "model" and any("“8”" in u for u in r.unread)


def test_a_model_that_never_passes_gives_way_to_the_rules():
    ask, seen = scripted(call("submit", changes=[GOOD[0] | {"item": "LASR"}]))
    r = model.read(EMAIL, ORDER, ask=ask)
    assert len(seen) == model.MAX_TURNS
    assert r.by == "rules" and "did not pass" in r.why_rules and r.changes[0].qty == 16


def test_a_missing_or_broken_model_gives_way_to_the_rules():
    assert model.read(EMAIL, ORDER).why_rules == "No language model is connected"
    for reply in (httpx.ConnectError("down"), {"choices": []}, {"error": "x"}, {"x_tier": "offline"}):
        model._cache.clear()
        r = model.read(EMAIL, ORDER, ask=scripted(reply)[0])
        assert r.by == "rules" and r.why_rules and len(r.changes) == 2


def test_prose_and_plain_json_calls():
    prose = {"choices": [{"message": {"content": "Sure! I will add 16 profiles."}}]}
    plain = {"choices": [{"message": {"content": "```json\n" + json.dumps({"changes": GOOD}) + "\n```"}}]}
    r = model.read(EMAIL, ORDER, ask=scripted(prose, plain)[0])
    assert r.by == "model" and len(r.changes) == 2


def test_the_model_cannot_pick_between_two_washes():
    order, email = WORLD.orders["SO-4126"], "We need 6 more washes."
    guess = {"op": "add", "item": "WSH9", "qty": 6, "quote": "6 more washes"}
    ask, _ = scripted(call("submit", changes=[guess]), call("submit", changes=[guess | {"item": None}]))
    r = model.read(email, order, ask=ask)
    assert r.changes[0].item is None and r.changes[0].options == ["WSH4", "WSH9"]


def test_the_request_carries_the_key_and_the_model_name(monkeypatch):
    sent = {}

    def fake(url, json, timeout, headers):
        sent.update(url=url, body=json, headers=headers)
        return httpx.Response(200, json={}, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", fake)
    monkeypatch.setenv("LLM_GATEWAY_URL", "https://llm.example/v1/")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "m")
    model.post([], "v", 1)
    assert sent["url"] == "https://llm.example/v1/chat/completions"
    assert sent["headers"]["authorization"] == "Bearer k" and sent["body"]["model"] == "m"
