import json

import httpx
import pytest
from fastapi.testclient import TestClient

from replaydesk import notes
from replaydesk.main import app
from replaydesk.sample import LIMITS, SHAPES, build

client = TestClient(app)
CAUSES = {"INV-117": "money", "INV-145": "access", "SUP-143": "contract"}
PAID = {"id": "INV-117", "note": "A supplier was paid twice for one order"}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def plan(**kw):
    r = client.post("/api/plan", json=kw)
    assert r.status_code == 200, r.text
    return r.json()


def answer_with(monkeypatch, content, status=200):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    real = httpx.AsyncClient

    def reply(request):
        if isinstance(content, Exception):
            raise content
        return httpx.Response(status, json={"model": "m", "choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(notes.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(reply), **kw))
    return client.post("/api/read-notes", json={"notes": [PAID]}).json()


@pytest.mark.parametrize("note,cause", [
    ("VAT was added twice", "money"), ("Order failed: the field was renamed", "contract"), ("Search timed out", "speed"),
    ("Taxi booking failed", ""), ("The total on this page is wrong", ""), ("It broke", "")])
def test_rules_place_a_note_only_when_one_cause_fits(note, cause):
    assert notes.by_rule(note) == cause


def test_unread_notes_block_the_limit_and_reading_them_frees_it():
    first = plan()
    assert not first["advised"]["limits_met"] and first["advised"]["weeks_needed"] is None
    then = plan(causes=CAUSES)
    assert then["advised"]["limits_met"] and then["advised"]["weeks_needed"] == 19
    assert then["advised"]["plan"]["Invoices and payments"] == ["contract_tests", "money_tests", "release_on_demand"]
    assert plan(causes=CAUSES, budget=18)["advised"]["limits_met"] is False


def test_the_two_popular_plans_lose_against_the_advice():
    faster = plan(causes=CAUSES, mine={a: ["affected_tests"] for a in SHAPES})
    saved = {a["area"]: a["now"]["hours"] - a["then"]["hours"] for a in faster["mine"]["areas"]}
    assert [a for a, h in saved.items() if h > 45] == ["Indirect buying"]
    assert faster["mine"]["major"] == 11
    alone = plan(causes=CAUSES, mine={a: ["ai_review"] for a in SHAPES})["mine"]
    assert alone["major"] == 14


def test_ai_review_answer_changes_with_the_tests_behind_it():
    row = next(r for r in plan(mine={})["ai_review"] if r["area"] == "Invoices and payments")
    assert row["answer"] == "no" and row["found_major"] == 2 and row["slip_major"] == 2
    full = plan(mine={"Invoices and payments": ["money_tests"]}, catch=100)["ai_review"]
    assert next(r for r in full if r["area"] == "Invoices and payments")["answer"] == "yes"


def test_effect_of_one_investment_depends_on_the_rest_of_the_plan():
    alone = plan(mine={})["effects"]["Direct buying"]
    assert alone["affected_tests"]["hours"] == 0
    after = plan(mine={"Direct buying": ["ai_review"]})["effects"]["Direct buying"]
    assert after["affected_tests"]["hours"] < 0


def test_own_file_and_faults():
    small = "\n".join(build().splitlines()[:20])
    assert plan(csv=small)["limits"] == {"Direct buying": 1}
    for body, words in (({"csv": "a,b"}, "Missing column"), ({"causes": {"NOPE": "money"}}, "NOPE"), ({"causes": {"INV-117": "magic"}}, "magic"),
                        ({"mine": {"Mars": []}}, "does not exist"), ({"costs": {"magic": 3}}, "magic")):
        r = client.post("/api/plan", json=body)
        assert r.status_code == 422 and words in r.json()["detail"]
    assert client.post("/api/plan", json={"budget": -1}).status_code == 422
    assert client.post("/api/plan", json={"costs": {"ai_review": 0}}).status_code == 422
    assert set(LIMITS) == set(SHAPES)


def test_model_reading_counts_only_with_a_quote_from_the_note(monkeypatch):
    good = answer_with(monkeypatch, 'Sure: [{"id": "INV-117", "cause": "money", "words": "paid twice"}]')
    assert good["source"] == "model" and good["readings"][0]["cause"] == "money"
    for bad in ('[{"id": "INV-117", "cause": "money", "words": "tax was wrong"}]', '[{"id": "INV-117", "cause": "money", "words": "paid"}]',
                '[{"id": "INV-117", "cause": "gremlins", "words": "paid twice"}]', "[]", '[{"id": "INV-117", "cause": "money"}]'):
        got = answer_with(monkeypatch, bad)["readings"][0]
        assert got["cause"] == "" and got["source"] == "rules" and got["why"]


@pytest.mark.parametrize("content,status", [("no list here", 200), (None, 200), ("[oops]", 200), ("[]", 500), (httpx.ConnectError("down"), 200)])
def test_a_broken_model_leaves_the_rules(monkeypatch, content, status):
    got = answer_with(monkeypatch, content, status)
    assert got["source"] == "rules" and "did not give" in got["why"] and got["readings"][0]["cause"] == ""


def test_without_a_model_the_answer_says_so():
    got = client.post("/api/read-notes", json={"notes": [PAID]}).json()
    assert got["source"] == "rules" and "No model" in got["why"]
    assert client.post("/api/read-notes", json={"notes": []}).status_code == 422
    assert json.dumps(got)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_planning_with_the_unchanged_records_keeps_the_limits():
    assert plan(csv=build())["advised"] == plan()["advised"]
    assert plan(limits={"Direct buying": 2})["limits"] == {**LIMITS, "Direct buying": 2}


def test_an_open_defect_says_why_and_keeps_its_place_once_it_has_a_cause():
    first, then = plan()["defects"], plan(causes=CAUSES)["defects"]
    assert [d["id"] for d in first] == [d["id"] for d in then]
    assert {d["id"]: d["why"] for d in first if d["why"]} == {
        "IND-145": "The note fits 2 causes. Choose one.", "INV-145": "The note fits 2 causes. Choose one.",
        "INV-117": "No known word in the note. Choose by hand.", "SUP-143": "No known word in the note. Choose by hand."}


def test_broken_characters_are_a_plain_fault():
    r = client.post("/api/plan", content=b'{"csv": "\\ud800"}', headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json() == {"detail": "The server could not read this input."}
