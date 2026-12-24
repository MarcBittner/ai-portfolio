import json

import httpx
import pytest
from fastapi.testclient import TestClient

from replay import llm, main
from replay.campaign import samples

api = TestClient(main.app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(llm, "_quiet_until", 0.0)


def post(path, **body):
    return api.post(f"/api/{path}", json=body)


def play(name, **more):
    weeks, dropped, plans = post("open", campaign=name).json()["now"]["weeks"], [], []
    while True:
        plan = post("plan", campaign=name, weeks=weeks, dropped=dropped, **more).json()
        plans.append(plan)
        dropped += [c["key"] for c in plan["claims"] if c["verdict"] == "drop"]
        now = post("measure", campaign=name, weeks=weeks, picks=[p["settings"] for p in plan["picks"]]).json()
        weeks = now["weeks"]
        if now["reached"]:
            return now["reached"], plans


def test_the_numbers_of_the_readme():
    front = post("open", campaign="front").json()
    assert (front["team"]["reached"], front["optimizer"]["reached"], front["chance"], front["card"]["runs"]) == (11, 9, 5.2, 96)
    assert play("front")[0] == 5
    for name in samples():
        o = post("open", campaign=name).json()
        assert o["chance"] < o["team"]["reached"] and (o["card"]["runs"], o["card"]["batch"], o["card"]["open_slots"]) == (96, 6, 2)
    assert play("front", guard=False)[0] == 2
    means = {n: [sum(w) / len(w) for w in post("score", campaign=n).json()["weeks"].values()] for n in ("front", "buffer")}
    assert means == {"front": [3.5, 5.0], "buffer": [4.25, 3.25]}  # agents, optimizer alone


def test_the_wrong_papers_are_dropped_in_week_three():
    _, plans = play("buffer")
    assert [c["code"] for c in plans[0]["claims"]] == ["UNTESTED"] * 2
    assert [c["code"] for c in plans[1]["claims"]] == ["AGAINST_OUR_DATA"] * 2


def test_step_by_step_equals_the_score():
    for name in samples():
        assert play(name)[0] == post("score", campaign=name).json()["weeks"]["agents"][0]


def test_the_browser_gets_no_hidden_result():
    c = samples()["front"]
    text = post("plan", campaign="front", weeks=c.weeks[:1]).text
    plan = json.loads(text)
    assert [n["id"] for n in plan["withheld"]] and all("result" not in p and "team" not in p for p in plan["picks"])
    assert len(post("open", campaign="front").json()["now"]["runs"]) == 6


def test_a_leaked_claim_is_dropped_and_steers_nothing():
    weeks = samples()["front"].weeks[:1]
    leaked = {"factor": "watts", "low": 60, "high": 80, "cites": ["m61"]}
    with_it, without = (post("plan", campaign="front", weeks=weeks, idea=i).json() for i in (leaked, None))
    assert (with_it["claims"][0]["by"], with_it["claims"][0]["code"]) == ("you", "NOT_KNOWN_YET")
    assert [p["settings"] for p in with_it["picks"]] == [p["settings"] for p in without["picks"]]


def answer(*texts):
    calls, left = [], list(texts)

    def fake(url, json, headers, timeout):
        calls.append(json["messages"][1]["content"])
        text = left.pop(0)
        if isinstance(text, Exception):
            raise text
        return httpx.Response(200, json={"model": "some-model", "choices": [{"message": {"content": text}}]})
    return fake, calls


GOOD = json.dumps({"claims": [
    {"factor": "watts", "low": 50, "high": 80, "why": "Soft power.", "cites": ["P7"]},
    {"factor": "oxygen_pct", "low": 1, "high": 2, "why": "Clear films.", "cites": ["P8", "m44"]},
    {"factor": "thick_nm", "low": 80, "high": 100, "why": "Thin.", "cites": ["m01"]}]})


def test_the_model_proposes_code_checks_and_the_reviewer_can_only_drop(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    review = json.dumps({"reviews": [{"claim": 1, "verdict": "keep", "reason": "ok"}, {"claim": 2, "verdict": "drop", "reason": "One run is not enough."},
                                     {"claim": 7, "verdict": "drop", "reason": "?"}]})
    fake, calls = answer("Here you are: " + GOOD, review)
    monkeypatch.setattr(llm.httpx, "post", fake)
    plan = post("plan", campaign="front", weeks=samples()["front"].weeks[:1]).json()
    assert [(c["verdict"], c["code"]) for c in plan["claims"]] == [("keep", "UNTESTED"), ("drop", "NOT_KNOWN_YET"), ("drop", "REVIEWER")]
    assert (plan["who"]["proposer"], plan["who"]["reviewer"], plan["who"]["model"]) == ("model", "model", "some-model")
    assert "m44" not in calls[1] and "final report" not in calls[0]


@pytest.mark.parametrize("bad", ["no json", "{}", '{"claims": 4}', '{"claims": [{"factor": "watts"}]}', '{"claims": [7]}', "[]", '{"claims": "abc"}',
                                 '{"claims":[{"factor":"watts","low":"x","high":2,"why":"","cites":[]}]}', httpx.ConnectError("gone"), httpx.ReadTimeout("slow")])
def test_a_bad_answer_falls_back_to_rules_and_says_so(monkeypatch, bad):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(llm.httpx, "post", answer(bad)[0])
    plan = post("plan", campaign="front", weeks=samples()["front"].weeks[:1]).json()
    assert plan["who"]["proposer"] == "rules" and plan["who"]["trouble"] and len(plan["picks"]) == 6


def test_a_dead_address_is_not_asked_each_week(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    fake, calls = answer(httpx.ConnectTimeout("dead"), GOOD, "{}")
    monkeypatch.setattr(llm.httpx, "post", fake)
    weeks = samples()["front"].weeks[:1]
    plans = [post("plan", campaign="front", weeks=weeks).json() for _ in range(3)]
    assert len(calls) == 1 and all(p["who"]["proposer"] == "rules" and p["who"]["trouble"] for p in plans)
    monkeypatch.setattr(llm, "_quiet_until", 0.0)
    assert post("plan", campaign="front", weeks=weeks).json()["who"]["proposer"] == "model"


def test_a_reviewer_that_fails_leaves_the_rules_in_charge(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(llm.httpx, "post", answer(GOOD, "sorry")[0])
    who = post("plan", campaign="front", weeks=samples()["front"].weeks[:1]).json()["who"]
    assert (who["proposer"], who["reviewer"]) == ("model", "rules") and who["trouble"]


OWN = "run,week,heat,time,result\n" + "".join(f"r{i},{i // 4 + 1},{i % 5},{i % 3},{20 + (i * 7) % 11}\n" for i in range(20))


def test_an_own_campaign_goes_all_the_way():
    first = post("open", campaign="own", csv=OWN, target=30).json()
    assert first["card"]["factors"] == ["heat", "time"] and first["team"]["reached"]
    assert post("plan", campaign="own", csv=OWN, target=30, weeks=first["now"]["weeks"]).json()["picks"]
    assert len(post("score", campaign="own", csv=OWN, target=30).json()["weeks"]["agents"]) == 8


@pytest.mark.parametrize(("csv", "says"), [
    ("", "Paste the runs"), ("a,b\n1,2", "no column run"), ("run,week,a,result\n1,1,1,1", "1 setting column"),
    (OWN.replace("20\n", "lots\n", 1), "not a number"), (OWN + "r1,1,1,1,1\n", "used twice"), (OWN + "x,1,1\n", "has 3 fields"),
    (OWN.replace(",1,", ",0,", 1), "whole number"), ("\n".join(OWN.split("\n")[:6]), "at least 12 runs"), ("run,week,a,a,result\n", "name of its own"),
    (OWN + "z,1,inf,1,1\n", "out of range"), ("\0", "not a text file"), (OWN + "".join(f"q{i},2,1,1,1\n" for i in range(200)), "at most 200"),
])
def test_a_bad_file_is_explained(csv, says):
    r = post("open", campaign="own", csv=csv, target=30)
    assert r.status_code == 422 and says in r.json()["error"]


def test_other_wrong_input():
    assert post("open", campaign="nothing").status_code == 422
    assert post("open", campaign="own", csv=OWN).status_code == 422
    assert post("open", campaign="own", csv=OWN, target=30, kept=90).status_code == 422
    assert post("plan", campaign="front", weeks=[]).status_code == 422
    assert post("measure", campaign="front", weeks=[], picks=[[1, 2, 3, 4]]).status_code == 422
    assert "error" in post("plan", campaign="front").json()
    assert api.post("/api/plan", content=b"x" * 500_000).status_code == 413


def test_a_target_out_of_reach_is_no_error():
    r = post("open", campaign="front", target=40, kept=90).json()
    assert r["team"]["reached"] is None and r["optimizer"]["reached"] is None and r["chance"] is None


def test_health_and_no_store():
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/api/start").headers["cache-control"] == "private, no-store"
