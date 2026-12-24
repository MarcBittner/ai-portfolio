import json

import httpx
import pytest
from test_plan import projects

from phipath import note
from phipath.plan import make_plan


@pytest.fixture
def plan():
    return make_plan(projects(), 14)


def good(plan):
    return {"opening": "We build the Shared model gateway and the Second country for shared parts. "
                       "That returns 310 hours a week for 14 weeks of work.",
            "projects": [{"name": r["name"], "decision": r["decision"], "line": "As planned."} for r in plan["projects"]],
            "ask": "With 15 weeks we would reach 320 hours."}


def test_a_note_that_agrees_with_the_plan_passes(plan):
    assert note.fault(good(plan), plan) == ""


def change(n, **kw):
    n.update(kw)


@pytest.mark.parametrize("spoil, says", [
    (lambda n: n["projects"].pop(), "left out"),
    (lambda n: n["projects"][3].update(decision="go"), "Care gap outreach agent"),
    (lambda n: n["projects"].append({"name": "Moon", "decision": "go", "line": "x"}), "Moon"),
    (lambda n: change(n, opening=n["opening"].replace("310", "410")), "410"),
    (lambda n: change(n, ask="Please approve forty more hours."), "40"),
    (lambda n: n["projects"][0].update(line="Returns 60 hours."), "60"),
    (lambda n: n["projects"][3].update(line="It goes live on Monday."), "contradicts"),
    (lambda n: n["projects"][0].update(line="This one is not ready."), "contradicts"),
    (lambda n: change(n, opening="We build the Shared model gateway."), "Second country"),
    (lambda n: change(n, opening=n["opening"] + " And the Shared search index."), "Shared search index"),
    (lambda n: change(n, ask="All of this is HIPAA compliant."), "promise"),
    (lambda n: change(n, ask="Care gap outreach agent will go live too."), "Care gap outreach agent"),
    (lambda n: change(n, opening=n["opening"] + " Visit note drafts is on hold."), "Visit note drafts"),
    (lambda n: change(n, ask=""), "ask"),
    (lambda n: change(n, ask=7), "ask"),
    (lambda n: change(n, projects="all"), "projects"),
])
def test_a_note_that_disagrees_is_refused_with_the_reason(plan, spoil, says):
    n = good(plan)
    spoil(n)
    assert says in note.fault(n, plan)


def reply(text, status=200):
    return httpx.MockTransport(lambda r: httpx.Response(status, json={"choices": [{"message": {"content": text}}]}))


def test_the_model_is_used_when_its_note_agrees(plan, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    out = note.write(plan, transport=reply("```json\n" + json.dumps(good(plan)) + "\n```"))
    assert out["source"] == "model" and out["opening"].startswith("We build")


@pytest.mark.parametrize("transport", [
    reply("Sure! Here is your note."), reply("{}"), reply("[1]"), reply("no", 500),
    httpx.MockTransport(lambda r: httpx.Response(200, text="<html>")),
    httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": []})),
    httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectTimeout("late"))),
])
def test_a_missing_or_wrong_model_gives_the_rule_note_and_says_why(plan, monkeypatch, transport):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    out = note.write(plan, transport=transport)
    assert out["source"] == "rules" and out["reason"]
    assert note.fault(out, plan) == ""


@pytest.mark.parametrize("weeks, choice", [(0, {}), (7.5, {}), (14, {}), (14, {"Care": "must", "Staff": "hold"}),
                                           (40, {}), (5, {"Care": "must"})])
def test_the_rule_note_passes_the_same_check(weeks, choice, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    plan = make_plan(projects(**choice), weeks)
    out = note.write(plan)
    assert out["source"] == "rules" and note.fault(out, plan) == ""
