import json

import pytest
from fastapi.testclient import TestClient

from signdesk.advice import advise, alternatives
from signdesk.main import app
from signdesk.model import Unavailable
from signdesk.note import write_note
from signdesk.sample import sample_practice

BEST = {"Marketing stack consolidation": 5, "Product content AI pipeline": 8, "B2B ordering portal": 11,
        "Agentic shopping pilot": 15}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


def signed():
    p = sample_practice()
    for d in p.proposals:
        d.signed = BEST.get(d.name)
    return p


def test_sample_advice_leaves_out_the_biggest_deal():
    a = advise(sample_practice())
    assert {d["name"]: d["start"] for d in a["deals"] if d["decision"] == "sign"} == BEST
    # Fees 360 + 280 + 210 + 150 = 1,000 thousand, less 60 hours of a data contractor at $170.
    assert a["contribution"] == 989_800 and a["contractor_cost"] == 10_200
    assert a["biggest_first"]["names"] == ["Omnichannel replatform"] and a["biggest_first"]["contribution"] == 690_000


def test_low_margin_deal_names_its_price():
    loyalty = next(d for d in advise(sample_practice())["deals"] if d["name"] == "Loyalty app refresh")
    # 90 x 115 + 900 x 75 + 90 x 80 = 85,050. At 35% margin the fee is 85,050 / 0.65 = 130,846.
    assert loyalty["decision"] == "reprice" and "$131,000" in loyalty["reason"] and "27.9%" in loyalty["reason"]


def test_a_late_start_names_the_role_that_is_missing():
    d = next(d for d in advise(sample_practice())["deals"] if d["name"] == "Marketing stack consolidation")
    assert d["start"] == 5 and d["decision"] == "sign"
    late = next(d for d in advise(sample_practice())["deals"] if d["name"] == "Product content AI pipeline")
    assert late["start"] == 8 and "week 1" in late["reason"]


def test_alternatives_price_the_refused_deals_and_the_hires():
    a = alternatives(sample_practice())
    big = a["anyway"]["Omnichannel replatform"]
    assert big["change"] == 690_000 - 989_800 and set(big["drops"]) == set(BEST)
    arch = next(h for h in a["hires"] if h["role"] == "Solution architect")
    assert arch["worth_it"] and "Omnichannel replatform" in arch["signs"]


def test_running_project_late_breaks_signed_work_and_each_repair_works():
    p = signed()
    assert advise(p)["fits"]
    p.running[1].weeks_left = 10
    a = advise(p)
    assert not a["fits"] and a["short"][0]["role"] == "Solution architect"
    assert {r["kind"] for r in a["repairs"]} == {"move", "contractors", "release"}
    for r in a["repairs"]:
        q = p.model_copy(deep=True)
        for n, s in r.get("starts", {}).items():
            q.proposal(n).signed = s
        for n, h in r.get("hours_a_week", {}).items():
            q.role(n).contractor_hours += h
        if r["kind"] == "release":
            q.proposals = [d for d in q.proposals if d.name != r["name"]]
        assert advise(q)["fits"], r


def test_running_work_alone_can_be_too_much():
    p = sample_practice()
    p.roles[0].people = 1
    a = advise(p)
    assert not a["fits"] and a["repairs"] and a["repairs"][0]["kind"] == "contractors"


GOOD = {"sign": "Please close Marketing stack consolidation (week 5), Product content AI pipeline (week 8), B2B ordering portal "
        "(week 11) and Agentic shopping pilot (week 15).",
        "not_now": "Hold Omnichannel replatform and Retail media reporting agent. Reprice Loyalty app refresh to $131,000."}


def note(**change):
    return write_note(sample_practice(), lambda *a: (json.dumps({**GOOD, **change}), "test model"))


def test_good_note_is_shown():
    assert note()["source"] == "model"


@pytest.mark.parametrize("change,why", [
    ({"sign": GOOD["sign"].replace("week 5", "week 4")}, "4"),
    ({"sign": GOOD["sign"].replace("B2B ordering portal", "the portal")}, "B2B ordering portal"),
    ({"sign": GOOD["sign"] + " Also Omnichannel replatform."}, "Omnichannel replatform"),
    ({"not_now": GOOD["not_now"].replace("$131,000", "$130,000")}, "130,000"),
    ({"not_now": 7}, "form"),
])
def test_note_that_contradicts_the_plan_is_replaced(change, why):
    n = note(**change)
    assert n["source"] == "rules" and why in n["note"] and "B2B ordering portal" in n["sign"]


def test_model_gone():
    def dead(*a):
        raise Unavailable("x")
    assert "did not answer" in write_note(sample_practice(), dead)["note"]


def test_http(client):
    s = client.get("/api/sample").json()
    assert client.get("/health").status_code == client.get("/").status_code == client.get("/app.js").status_code == 200
    a = client.post("/api/advise", json=s["practice"]).json()
    assert a["fits"] and client.post("/api/alternatives", json=s["practice"]).status_code == 200
    assert client.post("/api/note", json=s["practice"]).json()["source"] == "rules"


def test_note_when_nothing_fits(client):
    p = signed()
    p.running[1].weeks_left = 10
    r = client.post("/api/note", json=p.model_dump())
    assert r.status_code == 409 and "repair" in r.json()["error"]


@pytest.mark.parametrize("path,value,why", [
    (("roles", 0, "people"), -1, "people"), (("proposals", 0, "fee"), 0, "fee"), (("roles", 0, "people"), 1.5, "whole number"),
    (("proposals", 0, "latest"), 1, "latest start"),
    (("proposals", 1, "name"), "Omnichannel replatform", "called"), (("margin_floor",), "x", "margin floor"),
    (("proposals", 0, "hours"), {"Pilot": 4}, "Pilot"), (("proposals", 0, "name"), "\u200b", "visible"),
    (("proposals", 0, "name"), "\ud800", "proposals 1, name"),
    (("proposals", 0), 5, "proposals 1"),
])
def test_wrong_numbers_get_a_sentence(client, path, value, why):
    p = client.get("/api/sample").json()["practice"]
    at = p
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = value
    r = client.post("/api/advise", content=json.dumps(p), headers={"content-type": "application/json"})
    assert r.status_code == 422 and why in r.json()["error"]


def test_a_wrong_field_is_named_in_the_words_of_the_page(client):
    p = client.get("/api/sample").json()["practice"]
    p["proposals"][6]["weeks"] = -3
    assert client.post("/api/advise", json=p).json()["error"].startswith("Loyalty app refresh, weeks:")
    p["proposals"][6].update(weeks=9, latest=0)
    assert client.post("/api/advise", json=p).json()["error"].startswith("Loyalty app refresh, latest start: must be")


def test_oversized_and_broken_requests(client):
    assert client.post("/api/advise", content=b"x" * 50_000).status_code == 413
    assert client.post("/api/advise", content=b"{", headers={"content-type": "application/json"}).status_code == 422


def test_dead_model_address(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    n = client.post("/api/note", json=sample_practice().model_dump()).json()
    assert n["source"] == "rules" and "did not answer" in n["note"]


def test_a_signed_deal_that_would_run_past_the_plan_gets_a_sentence(client):
    p = signed().model_dump()
    p["proposals"][5]["weeks"] = 20
    r = client.post("/api/advise", json=p)
    assert r.status_code == 422
    assert r.json()["error"] == "Agentic shopping pilot: signed for week 15, so it can run 12 weeks at most inside this plan."


def test_an_empty_name_gets_plain_words(client):
    p = sample_practice().model_dump()
    p["proposals"][0]["name"] = ""
    assert client.post("/api/advise", json=p).json()["error"] == "proposals 1, name: write a name."


def test_repair_prices_are_all_measured_against_the_signed_plan():
    # The plan counted on 60 contractor hours at $170 = $10,200. Moving the start makes them unnecessary, and so does releasing
    # the $210,000 client. 20 architect hours in 3 weeks at $240 cost $14,400 on top.
    p = signed()
    p.running[1].weeks_left = 10
    costs = {r["kind"]: r["cost"] for r in advise(p)["repairs"]}
    assert costs == {"move": -10_200, "contractors": 14_400, "release": 199_800}


def test_a_deal_whose_contractors_cost_more_than_its_fee_says_so():
    p = sample_practice()
    p.proposals = [p.proposals[4]]
    p.roles[2].people, p.roles[2].contractor_hours, p.roles[2].contractor_rate = 2, 100, 2000
    p.running[2].weeks_left = 26
    d = advise(p)["deals"][0]
    assert d["decision"] == "hold" and "more than its fee" in d["reason"]


def test_a_search_that_stopped_early_is_not_used_for_comparisons(monkeypatch):
    assert all(x["proven"] for x in alternatives(sample_practice())["hires"])
    monkeypatch.setattr("signdesk.planner.MAX_STEPS", 12)
    p = sample_practice()
    a, other = advise(p), alternatives(p)
    assert not a["proven"] and a["contribution"] >= a["biggest_first"]["contribution"]
    assert not any(x["proven"] for x in other["hires"]) and not any(x["proven"] for x in other["anyway"].values() if x)
