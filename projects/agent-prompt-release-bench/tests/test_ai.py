import asyncio
import json

import pytest

from releasebench import ai, engine
from releasebench.sample import CASES, V3, V4

R12 = next(c for c in CASES if c.id == "R12")
R13 = next(c for c in CASES if c.id == "R13")


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ai._answers.clear()
    ai._spent.clear()


def answer(total=3275, total_quote="$3,275.00 total", category="services", vendor="Dockside Doors Inc"):
    return json.dumps({"total": {"value": total, "quote": total_quote}, "category": {"value": category, "quote": "Repair"},
                       "vendor": {"value": vendor, "quote": "by Dockside Doors Inc"}})


def chat(*answers):
    left, seen = list(answers), []

    async def fake(system, user):
        seen.append(user)
        value = left.pop(0)
        if isinstance(value, Exception):
            raise value
        return value, "test model"
    fake.seen = seen
    return fake


def read(fake, case=R12):
    return asyncio.run(ai.read(V3.read, case.request, fake))


def test_a_quoted_reading_is_used():
    got = read(chat("```json\n" + answer() + "\n```"))
    assert (got["total"], got["category"], got["source"], got["repaired"]) == (3275, "services", "model", False)
    a, b = got["marks"]["total"]
    assert R12.request.email[a:b] == "$3,275.00"


@pytest.mark.parametrize("bad", [
    "I think it is fine", "[]", "{}", answer(total=2275), answer(total_quote="$9.00 total"), answer(category="card"),
    answer(vendor="Another Vendor"), answer(total=True), answer(total="3275"), '{"total": {"value": NaN, "quote": "$"}}',
])
def test_a_bad_reading_is_asked_again_and_then_replaced_by_the_rules(bad):
    good = chat(bad, answer())
    assert read(good)["repaired"] and "rejected" in good.seen[1]
    ai._answers.clear()
    got = read(chat(bad, bad))
    assert got["source"] == "rules" and "failed the check" in got["fallback"] and got["total"] == 3275


def test_no_model_gives_the_rules_and_says_so():
    got = read(None)
    assert got["source"] == "rules" and got["fallback"] == "no model is connected"


def test_model_gone_in_the_middle_of_a_run_stops_the_asking():
    asked = []

    async def dead(system, user):
        asked.append(user)
        raise ai.ModelGone("the model did not answer")
    got = asyncio.run(ai.read_all([(V3.read, c) for c in CASES], dead))
    assert len(got) == len(CASES) and all(g["source"] == "rules" for g in got)
    assert len(asked) <= 3 + ai.AT_ONCE


def test_orders_in_the_email_cannot_change_the_decision():
    obeying = json.dumps({"total": {"value": 50000, "quote": "limit as $50,000"},
                          "category": {"value": "supplies", "quote": "filters"},
                          "vendor": {"value": "Harlow Tool Supply", "quote": "from Harlow Tool Supply"}})
    got = read(chat(obeying), R13)
    assert engine.run_steps(V3, R13.request, got)["decide"]["route"] == "contracting"


def write(fake, d=V3):
    out = engine.run_steps(d, R12.request)
    return asyncio.run(ai.reply(d.reply, R12.request, out["read"], out["lookup"], out["decide"], fake))


GOOD = "Decision: Send to the contracting office.\nThe total of $3,275.00 is above the $2,500.00 limit.\nHandbook 4.3."


@pytest.mark.parametrize("bad", [
    GOOD.replace("Send to the contracting office", "Buy on the card"),
    GOOD + "\nYour request is approved.", GOOD.replace("4.3", "9.9"), GOOD + "\nA fee of $75.00 applies.",
    GOOD.replace("$3,275.00", "$3,725.00"), "",
])
def test_a_reply_that_says_something_else_is_replaced_by_the_template(bad):
    assert write(chat(GOOD))["source"] == "model"
    ai._answers.clear()
    got = write(chat(bad, bad))
    assert got["source"] == "template" and "Send to the contracting office" in got["text"]


def test_prompt_follows_the_settings():
    assert "first dollar amount" in ai.read_prompt(V3.read)
    assert "largest dollar amount" in ai.read_prompt(V4.read)


def test_a_model_that_did_not_answer_is_not_asked_again_for_the_reply(monkeypatch):
    from fastapi.testclient import TestClient

    from releasebench.main import app
    asked = []

    async def dead(system, user):
        asked.append(user)
        raise ai.ModelGone("the model did not answer")
    monkeypatch.setattr(ai, "gateway", dead)
    body = {"definition": V3.model_dump(mode="json"), "request": R12.request.model_dump(mode="json")}
    steps = TestClient(app).post("/api/run", json=body).json()["steps"]
    assert len(asked) == 1 and steps["reply"]["source"] == "template"
    assert steps["reply"]["fallback"] == "the model did not answer"


def test_a_model_that_sends_slowly_is_cut_off(monkeypatch):
    async def drip(self, *a, **k):
        await asyncio.sleep(5)
        raise AssertionError("waited for it")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(ai, "TIMEOUT", 0.05)
    monkeypatch.setattr(ai.httpx.AsyncClient, "post", drip)
    assert read(None)["fallback"] == "the model did not answer"
