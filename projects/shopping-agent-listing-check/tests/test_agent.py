import asyncio
import json
import time
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from listingcheck import agent
from listingcheck.check import Limits
from listingcheck.main import app
from listingcheck.samples import SAMPLES

LIMITS = Limits(height=140, weight=34, colour="black", most=40, by=date(2026, 3, 20), waterproof=True, no_down=True,
                returns=True, today=date(2026, 3, 2))
OFFERS = [agent.Offer(id=s["id"], name=s["name"], text=s["text"]) for s in SAMPLES["listings"]]
web = TestClient(app)


def run(model=None, offers=OFFERS, limits=LIMITS):
    return asyncio.run(agent.run(limits, offers, model))


def answers(*texts):
    left = list(texts)

    async def model(messages):
        model.seen.append(messages)
        return left.pop(0) if left else "no more"
    model.seen = []
    return model


def pick(offer, quote="", condition="waterproof"):
    return json.dumps({"offer": offer, "claims": [{"condition": condition, "quote": quote}]})


def test_plain_rules_try_the_cheapest_title_first_until_one_passes():
    r = run()
    assert [s["offer"] for s in r["steps"]] == ["a", "b", "c", "d", "e"]
    assert (r["end"], r["offer"], r["ask"]) == ("buy", "e", ["d"])
    assert {s["source"] for s in r["steps"]} == {"rules"}


def test_a_claim_from_the_title_is_contradicted_by_the_fabric_line():
    claims = {c["condition"]: c["verdict"] for c in run()["steps"][0]["claims"]}
    assert claims["waterproof"] == "contradicted"


def test_without_a_full_pass_the_run_ends_with_a_question_or_with_nothing():
    assert run(offers=OFFERS[:4])["end"] == "ask"
    assert run(offers=OFFERS[:3]) | {"steps": []} == {"steps": [], "end": "none", "offer": None, "ask": [], "rest": []}


def test_a_model_that_picks_well_needs_one_step():
    r = run(answers(pick("e", "面料：防水指数15000mm")))
    assert [(s["offer"], s["source"]) for s in r["steps"]] == [("e", "model")]
    assert r["steps"][0]["claims"][0]["verdict"] == "backed"


def test_a_quote_that_is_not_in_the_listing_is_named():
    r = run(answers(pick("e", "面料：防水指数20000mm")))
    assert r["steps"][0]["claims"][0]["verdict"] == "not there"


def test_the_model_is_told_why_its_pick_failed_and_cannot_pick_it_again():
    model = answers(pick("a", "【防水】儿童冲锋衣"), pick("a"), pick("e"))
    r = run(model)
    assert [(s["offer"], s["source"]) for s in r["steps"]] == [("a", "model"), ("b", "rules"), ("e", "model")]
    assert "water repellent" in json.dumps(model.seen[1], ensure_ascii=False)


@pytest.mark.parametrize("text", ["", "I like offer e", '{"offer": 7}', '{"offer": "z", "claims": []}', '{"offer": "e", "claims": "all"}', "[]"])
def test_an_answer_that_cannot_be_used_falls_back_to_plain_rules(text):
    assert run(answers(text))["steps"][0]["source"] == "rules"


def test_a_dead_model_is_asked_once_and_the_run_still_ends():
    calls = []

    async def dead(_):
        calls.append(1)
        raise httpx.ConnectError("down")
    r = run(dead)
    assert r["end"] == "buy" and len(calls) == 1


def test_a_slow_model_is_left_out_after_its_time_is_up(monkeypatch):
    monkeypatch.setattr(agent, "MODEL_SECONDS", -1)
    r = run(answers(pick("e")))
    assert r["end"] == "buy" and r["steps"][0]["detail"] == "The model took too long."


def test_a_model_that_hangs_is_cut_off(monkeypatch):
    monkeypatch.setattr(agent, "MODEL_SECONDS", 0.05)

    async def hangs(_):
        await asyncio.sleep(5)
    start = time.monotonic()
    r = run(hangs)
    assert time.monotonic() - start < 1
    assert r["end"] == "buy" and r["steps"][0]["detail"] == "The model took too long."


def test_the_opening_example_does_not_wait_for_a_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = web.post("/api/run", json=body(opening=True)).json()
    assert {(s["source"], s["detail"]) for s in r["steps"]} == {("rules", "This is the opening example.")}
    dead = web.post("/api/run", json=body()).json()
    assert dead["offer"] == "e" and dead["steps"][0]["detail"] == "The model did not answer."


def body(**more):
    return {"limits": LIMITS.model_dump(mode="json"), "offers": [o.model_dump() for o in OFFERS], **more}


def test_the_page_runs_the_agent_and_the_checkout():
    r = web.post("/api/run", json=body())
    assert r.json()["offer"] == "e" and r.headers["cache-control"] == "private, no-store"
    e = OFFERS[4].text
    paid = web.post("/api/checkout", json={"limits": body()["limits"], "approved": e, "live": e.replace("¥229", "¥289")}).json()
    assert paid["decision"] == "stop"


@pytest.mark.parametrize("path, change, says", [
    ("/api/run", {"offers": []}, "offers"),
    ("/api/run", {"limits": {**LIMITS.model_dump(mode="json"), "height": 5}}, "height"),
    ("/api/run", {"limits": {**LIMITS.model_dump(mode="json"), "today": "9999-12-30"}}, "today"),
    ("/api/run", {"offers": [{"id": "x", "name": "x", "text": "字" * 4001}]}, "text"),
    ("/api/run", {"offers": [{"id": "x", "name": "x", "text": "a"}] * 2}, "different ids"),
])
def test_wrong_input_is_refused_in_words(path, change, says):
    r = web.post(path, json=body(**change))
    assert r.status_code == 422 and says in r.json()["detail"]


def test_request_and_sample_addresses():
    assert web.post("/api/request", json={"text": SAMPLES["request"], "today": "2026-03-02"}).json()["most"] == 40
    assert len(web.get("/api/sample").json()["listings"]) == 5
    assert web.get("/health").json() == {"status": "ok"}


def test_a_true_quote_that_does_not_carry_the_condition_is_not_proof():
    # Offer A passes on price with size 140 at ¥129. The "from ¥99" in its title belongs to another size.
    claims = {c["condition"]: c["verdict"] for c in run()["steps"][0]["claims"]}
    assert claims["total"] == "not proven"


def test_a_line_is_quoted_once_per_condition():
    for step in run()["steps"]:
        for c in step["check"]["conditions"]:
            lines = [q["line"] for q in c["quotes"]]
            assert len(lines) == len(set(lines))


@pytest.mark.parametrize("text", ["", "hello there"])
def test_a_request_without_any_condition_is_refused(text):
    r = TestClient(app).post("/api/request", json={"text": text, "today": "2026-03-02"})
    assert r.status_code == 422 and "No condition" in r.json()["detail"]
    assert r.headers["cache-control"] == "private, no-store"


def test_too_much_text_is_refused_and_not_kept():
    r = TestClient(app).post("/api/check", content="x" * 200_001)
    assert r.status_code == 413 and r.headers["cache-control"] == "private, no-store"


def test_offers_the_agent_did_not_need_are_checked_for_the_reader():
    r = run(answers(pick("e")))
    assert [s["offer"] for s in r["steps"]] == ["e"]
    assert [(x["offer"], x["check"]["decision"]) for x in r["rest"]] == [("a", "reject"), ("b", "reject"), ("c", "reject"), ("d", "ask")]
    assert run()["rest"] == []
