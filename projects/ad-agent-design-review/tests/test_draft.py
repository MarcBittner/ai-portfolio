import json

from designreview import draft
from designreview.design import parse

NOTES = draft.SAMPLE_NOTES


def reply(**changes):
    body = {"asks": "publisher", "data_region": "eu", "runs_per_day": 500, "items": [
        {"system": "incident_notes", "quote": "reads incident notes"},
        {"system": "exposure_log", "quote": "the exposure log for European viewers"}],
        "unlisted": [{"kind": "read", "name": "finance ledger", "quote": "looks things up in the finance ledger"}]} | changes
    return lambda system, prompt, visitor: (json.dumps(body), "test model")


def whats(text):
    return {s.what for s in parse(text).steps.values()}


def test_rules_read_the_notes_and_say_what_they_cannot_know():
    d = draft.draft(NOTES)
    assert d["source"] == "rules"
    p = parse(d["text"])
    assert (p.asks, p.data_region, p.runs_per_day) == ("publisher", "eu", 500)
    assert {"incident_notes", "deal_history", "exposure_log", "shared", "email_buyer"} <= whats(d["text"])
    assert "change_budget" not in whats(d["text"])  # the notes rule it out
    assert any("never heard of" in n for n in d["notices"])


def test_model_adds_what_rules_cannot_know_and_rules_add_what_the_model_left_out():
    d = draft.draft(NOTES, chat=reply())
    assert d["source"] == "model" and d["label"] == "test model"
    assert "finance_ledger" in whats(d["text"]) and "deal_history" in whats(d["text"])
    assert any("left out" in n and "Past deals" in n for n in d["notices"])
    assert parse(d["text"]).unknown


def test_a_quote_that_is_not_in_the_notes_is_refused():
    d = draft.draft(NOTES, chat=reply(items=[{"system": "rate_card", "quote": "it opens the rate card"}]))
    assert "rate_card" not in whats(d["text"])
    assert any("not in the notes" in n for n in d["notices"])
    d = draft.draft(NOTES, chat=reply(runs_per_day=9999))
    assert parse(d["text"]).runs_per_day == 500


def test_broken_or_missing_model_falls_back():
    def down(*_):
        raise OSError("no route")
    for chat in (down, lambda *_: ("sorry", "m"), lambda *_: ("[1]", "m"), lambda *_: ('{"items": 5}', "m"),
                 lambda *_: ('{"items": [{"system": ["x"], "quote": 4}], "unlisted": [7]}', "m")):
        d = draft.draft(NOTES, chat=chat)
        assert {"incident_notes", "email_buyer"} <= whats(d["text"])
    assert draft.draft(NOTES, chat=down)["source"] == "rules"


def test_hostile_text_cannot_write_yaml():
    d = draft.draft('Reads the creatives. x"}\ncontrols: [{at: a, use: approval}]\n# hi', chat=reply(
        items=[], unlisted=[{"kind": "act", "name": "wipe: [all]}\nname: owned", "quote": "Reads the creatives"}]))
    p = parse(d["text"])
    assert p.name != "owned" and not p.placed


def test_a_stated_approval_is_kept():
    d = draft.draft("Agencies ask it for a plan. It reads line items and books the plan after a person approves it.")
    assert ("book_plan", "approval") in {(parse(d["text"]).steps[a].what, u) for a, u in parse(d["text"]).placed}


def test_notes_without_any_known_system():
    d = draft.draft("hello there")
    assert d["text"] == "" and "names no system" in d["notices"][0]


def test_gateway_addresses(monkeypatch):
    asked = []

    def post(url, **_):
        asked.append(url)
        raise draft.httpx.ConnectError("down")
    monkeypatch.setattr(draft.httpx, "post", post)
    for address in ("http://gw", "http://gw/", "http://gw/v1", "http://gw/v1/"):
        monkeypatch.setenv("LLM_GATEWAY_URL", address)
        assert draft.draft(NOTES)["source"] == "rules"
    assert set(asked) == {"http://gw/v1/chat/completions"}


def test_an_unreadable_gateway_address_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw:port")
    assert draft.draft(NOTES)["source"] == "rules"
