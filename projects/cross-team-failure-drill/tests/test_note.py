import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from faildrill import note
from faildrill.main import app

client = TestClient(app)

FACTS = {
    "journey": "Draft a title commitment", "promise": "25.0 s",
    "worst_now": "When model-provider stops answering, the customer gets an error after 60.5 s.", "worst_after": "18.1 s",
    "changes": [
        {"team": "AI platform", "service": "model-gateway", "to": "model-provider",
         "what": ["tries 3 to 2", "timeout 8.0 s to 6.6 s"], "without": "when model-provider stops answering, the customer gets an error after 60.5 s."},
        {"team": "Data partners", "service": "records-adapter", "to": "county-search",
         "what": ["send the same request key on every try"], "without": "when county-search stops answering, the paid county search happens 2 times."},
    ],
    "not_asked": ["Orders"],
}
GOOD = {
    "opening": "Today a customer can wait 60.5 seconds for an error. With both changes the longest wait is 18.1 seconds.",
    "teams": [{"team": "Data partners", "reason": "The same key lets county-search see a repeat, so nothing is bought twice."},
              {"team": "AI platform", "reason": "Fewer tries at model-provider leave time for the smaller model."}],
}


def draft(**over):
    return json.loads(json.dumps(GOOD)) | over


def ask(monkeypatch, reply):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    note._recent.clear()

    async def chat(_):
        if isinstance(reply, Exception):
            raise reply
        return (reply if isinstance(reply, str) else json.dumps(reply)), "test model"
    return asyncio.run(note.write(note.Facts(**FACTS), chat))


def test_a_sound_draft_is_shown_with_the_settings_from_the_plan(monkeypatch):
    r = ask(monkeypatch, "```json\n" + json.dumps(GOOD) + "\n```")
    assert (r["source"], r["label"]) == ("model", "test model")
    assert [t["team"] for t in r["teams"]] == ["AI platform", "Data partners"]
    assert r["teams"][0]["changes"] == [{"call": "model-gateway to model-provider", "what": FACTS["changes"][0]["what"]}]


@pytest.mark.parametrize("bad, why", [
    (draft(opening="Today a customer can wait 45 seconds for an error message."), "a number that is not in the drill results (45)"),
    (draft(opening="Today seven customers wait for an error message at peak."), "(7)"),
    (draft(teams=GOOD["teams"][:1]), "exactly the teams"),
    (draft(teams=GOOD["teams"] + [{"team": "Orders", "reason": "Please help."}]), "exactly the teams"),
    (draft(teams=[GOOD["teams"][0], {"team": "AI platform", "reason": "Please retry less."}]), "which call is meant (model-provider)"),
    (draft(opening="Orders must also change its timeouts before Friday comes."), "asked something of Orders"),
    (draft(opening="We guarantee that this can never happen to a customer."), "promised too much"),
])
def test_an_unsound_draft_is_thrown_away_and_says_why(monkeypatch, bad, why):
    r = ask(monkeypatch, bad)
    assert r["source"] == "rules"
    assert why in r["why"]


@pytest.mark.parametrize("reply", ["no json", "{}", "[1]", '{"opening": 5}', "", httpx.ConnectError("x"), TimeoutError(),
                                   ValueError("no model available"), KeyError("choices")])
def test_a_broken_model_still_gives_a_note(monkeypatch, reply):
    r = ask(monkeypatch, reply)
    assert r["source"] == "rules" and len(r["teams"]) == 2


def test_the_rule_based_note_passes_the_same_check():
    facts = note.Facts(**FACTS)
    assert note.problem(note.by_rule(facts), facts) == ""


def test_the_hourly_limit_falls_back_and_then_recovers():
    note._recent.clear()
    assert [note.over_limit(t) for t in range(note.CALLS_PER_HOUR)] == [False] * note.CALLS_PER_HOUR
    assert note.over_limit(100)
    assert not note.over_limit(3700)


def test_over_http_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/note", json=FACTS).json()
    assert (r["source"], r["why"]) == ("rules", "No model is connected.")
    assert client.post("/api/note", json=FACTS | {"changes": []}).status_code == 422
    assert client.post("/api/note", json=FACTS | {"journey": "x" * 500}).status_code == 422
    assert client.get("/health").status_code == 200


def test_an_unreachable_gateway_does_not_break_the_page(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9/v1")
    note._recent.clear()
    r = client.post("/api/note", json=FACTS)
    assert r.status_code == 200 and "did not answer" in r.json()["why"]
