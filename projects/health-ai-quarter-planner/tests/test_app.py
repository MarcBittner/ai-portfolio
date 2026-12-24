from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from aiquarter.main import app
from aiquarter.sample import sample

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def plan(portfolio, previous=None):
    r = client.post("/api/plan", json={"portfolio": portfolio, "previous": previous})
    assert r.status_code == 200, r.text
    return r.json()


def status(p):
    return {d["id"]: d["status"] for d in p["decisions"]}


def fresh():
    return client.get("/api/sample").json()


def test_sample_agreements_read_as_a_person_would_read_them():
    t = {a.id: a.terms for a in sample().agreements}
    answers = {k: (v.train, v.outside, v.abroad, v.link, v.human_review, v.smallest_cell, v.notice_days)
               for k, v in t.items() if k not in ("public", "internal")}
    assert answers == {
        "medicare": ("ask", "ask", "no", "yes", None, 11, 30),
        "north": ("no", "no", "no", "ask", None, 20, 28),
        "river": ("ask", "ask", "no", "silent", True, 11, 30),
        "charts": ("no", "ask", "no", "no", True, None, 28),
        "nursing": ("yes", "yes", "silent", "yes", None, 11, 28)}
    assert t["river"].purposes == ["utilization_review"]


def test_refusal_and_recovery():
    """The path the README walks: a refusal takes work out, a new design brings it back."""
    before = fresh()
    first = plan(before)
    assert first["complete"]
    assert status(first)["auth-summary"] == "later" and status(first)["high-need"] == "hold"

    refused = {**before, "replies": [{"work": "auth-summary", "agreement": "river", "rule": "outside",
                                      "answer": "refused"}]}
    second = plan(refused, before)
    assert status(second)["auth-summary"] == "stop" and status(second)["high-need"] == "later"
    # The table that links two agencies' people may not be built before the agency has said yes.
    bars = next(d["bars"] for d in second["decisions"] if d["id"] == "high-need")
    assert next(b["from"] for b in bars if b["kind"] == "table") > next(b["to"] for b in bars if b["kind"] == "wait")
    moved = {c["id"]: c for c in second["changes"]}
    assert "refused" in moved["auth-summary"]["why"] and "left the plan" in moved["high-need"]["why"]

    options = client.post("/api/ways", json={"portfolio": refused, "work": "auth-summary"}).json()
    assert [o["changes"] for o in options] == [["own"]]
    works = [options[0]["work"] if w["id"] == "auth-summary" else w for w in refused["works"]]
    third = plan({**refused, "works": works}, refused)
    assert status(third)["auth-summary"] in ("start", "later")
    assert third["complete"] and third["total_k"] == options[0]["total_k"] > second["total_k"]


def test_two_visitors_do_not_see_each_other():
    a, b = fresh(), fresh()
    b["team"]["data_engineer"]["people"] = 1.5
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(plan, [a, b, a, b]))
    assert got[0] == got[2] and got[1] == got[3] and got[0]["total_k"] > got[1]["total_k"]


def test_the_work_list_survives_a_trip_through_a_spreadsheet():
    p = fresh()
    text = client.post("/api/sheet/out", json=p).json()["csv"]
    assert client.post("/api/sheet/in", json={"portfolio": p, "csv": text}).json() == p
    tabs = "Name\tPurpose\tTables\tMethod\tValue_k\nNew idea\tquality improvement\tArea profile\tprompt\t$1,200"
    works = client.post("/api/sheet/in", json={"portfolio": p, "csv": tabs}).json()["works"]
    assert [(w["id"], w["value_k"], w["due_week"]) for w in works] == [("new-idea", 1200, 13)]


@pytest.mark.parametrize("text,message", [
    ("", "empty"),
    ("name,purpose\nx,y", "Missing: tables"),
    ("name,purpose,tables,method,value_k,colour", "Unknown column: colour"),
    ("name,purpose,tables,method,value_k", "no work"),
    ("name,purpose,tables,method,value_k\nA,research,Nowhere,train,1", "Row 2: no table is called 'Nowhere'"),
    ("name,purpose,tables,method,value_k\nA,research,Area profile,train,lots", "Row 2: value_k is 'lots'"),
    ("name,purpose,tables,method,value_k\nA,fun,Area profile,train,1", "Row 2: purpose"),
    ("name,purpose,tables,method,value_k\nA,research,Area profile,train,nan", "Row 2: value_k"),
])
def test_bad_sheets_name_the_row(text, message):
    r = client.post("/api/sheet/in", json={"portfolio": fresh(), "csv": text})
    assert r.status_code == 422 and message in " ".join(r.json()["detail"])


def test_broken_portfolios_are_refused_in_plain_words():
    p = fresh()
    p["tables"][0]["tables"] = ["stays"]
    r = client.post("/api/plan", json={"portfolio": p})
    assert r.status_code == 422 and "in a circle" in r.json()["detail"][0]
    p = fresh()
    p["team"]["data_engineer"]["people"] = -1
    assert client.post("/api/plan", json={"portfolio": p}).status_code == 422
    assert client.post("/api/plan", content=b"x" * 1_100_000).status_code == 413
    assert client.post("/api/ways", json={"portfolio": fresh(), "work": "nope"}).status_code == 404


def test_a_far_off_date_is_refused_not_a_crash():
    for start in ("9999-12-20", "0002-01-04"):
        r = client.post("/api/plan", json={"portfolio": {**fresh(), "start": start}})
        assert r.status_code == 422 and "start" in r.json()["detail"][0]


def test_a_file_without_the_optional_parts_comes_back_complete():
    p = {k: v for k, v in fresh().items() if k not in ("replies", "away", "assumptions")}
    whole = plan(p)["portfolio"]
    assert whole["replies"] == [] and whole["away"] == [] and whole["assumptions"]["rules_value_lost"] == 35


def test_a_change_that_moves_nothing_is_told_apart_from_no_change():
    p = fresh()
    assert plan(p)["changes"] is None and plan(p, p)["changes"] == []


def test_a_wrong_address_leads_back_to_the_plan():
    r = client.get("/no-such-page", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/"
    assert client.get("/api/nope", follow_redirects=False).status_code == 404


def test_one_very_long_clause_can_still_be_used():
    text = "The data may be used for quality improvement " + "and related work " * 200
    r = client.post("/api/read", json={"text": text}).json()
    p = fresh()
    p["agreements"][0] |= {"text": text, "terms": r["terms"], "quotes": r["quotes"]}
    assert r["terms"]["purposes"] == ["quality_improvement"] and plan(p)["total_k"] > 0


def test_empty_teams_and_empty_lists_still_answer():
    p = fresh()
    assert plan({**p, "works": []})["total_k"] == 0
    r = plan({**p, "team": {}})
    assert r["total_k"] == 0 and set(status(r).values()) <= {"stop", "late"}


def test_reading_without_a_model_says_so(monkeypatch):
    text = {"text": sample().agreements[1].text}
    assert client.post("/api/read", json=text).json()["source"] == "Plain rules (no model)"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/read", json=text)
    assert r.status_code == 200 and "gave no usable answer" in r.json()["source"]
    assert r.json()["terms"]["train"] == "no"
