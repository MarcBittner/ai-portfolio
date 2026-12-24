from datetime import date

import pytest
from fastapi.testclient import TestClient

from promise import main
from promise.sample import sample

client = TestClient(main.app)
TABLES = sample(date(2026, 10, 5))


def post(path, choices=None, **more):
    return client.post(path, json={"tables": TABLES, "choices": choices or {}, **more})


def test_health_and_sample():
    assert client.get("/health").json() == {"status": "ok"}
    tables = client.get("/api/sample").json()
    assert date.fromisoformat(tables["starts_on"]).weekday() == 0 and "@" not in tables["work"]


def test_plan_calls_note_and_file_agree():
    d = post("/api/plan").json()
    assert d["headline"] == "Every promise holds if 2 colleges accept a new date and 1 approves more hours."
    assert "5 of 26" in d["alone"]
    moves = [c for c in d["calls"] if c["kind"] == "move"]
    assert [c["college"] for c in moves] == ["Elmhollow", "Fenwater"]
    assert all(c["title"] in d["note"] for c in d["calls"])
    assert d["file"].count("\n") == len(d["work"]) + 1
    for p in d["people"]:
        assert all(used <= room + 0.05 for used, room in zip(p["weeks"], p["room"], strict=True))


def test_a_refusal_breaks_a_promise_and_outside_help_mends_it():
    no = {"dates": {"EH-1": "keep"}}
    assert post("/api/plan", no).json()["headline"].startswith("1 promise breaks")
    option = post("/api/option", no, kind="outside").json()
    assert (option["missed"], option["moved"], option["spend"]) == (0, 0, 6960)
    mended = post("/api/plan", {**no, "budget": option["choices"]["budget"]}).json()
    assert mended["headline"] == "Every promise holds if 1 college approves more hours." and mended["spend"] == 6960
    paid = post("/api/plan", {**no, "budget": option["choices"]["budget"], "funding": {"Bramwell Tech": "yes"}}).json()
    assert paid["headline"] == "Every promise holds."


def test_a_college_that_refuses_to_pay_loses_contract_work_but_not_the_incident():
    no = {"funding": {"Bramwell Tech": "no"}}
    d = post("/api/plan", no).json()  # 76 h bought, 70 h of incident and legal work: 24 h more does not fit
    status = {w["id"]: w["status"] for w in d["work"] if w["college"] == "Bramwell Tech"}
    assert status == {"BT-1": "on time", "BT-2": "on time", "BT-3": "on time", "BT-4": "on time", "BT-5": "nobody"}
    assert d["carried"] == [] and d["headline"] == "1 promise breaks: Bramwell Tech."
    miss = next(c for c in d["calls"] if c["kind"] == "miss")
    assert "refused more hours" in miss["text"] and "beyond the hours in your contract" in miss["message"]
    fewer = {**TABLES, "colleges": TABLES["colleges"].replace(",76,185", ",52,185")}
    d = client.post("/api/plan", json={"tables": fewer, "choices": no}).json()
    assert d["carried"] == [{"college": "Bramwell Tech", "hours": 18.0, "cost": 3330.0}]


@pytest.mark.parametrize("choices", [{"people": {"BT-1": "Dev Pillai"}}, {"dates": {"AF-1": "ask"}},
                                     {"budget": -1}, {"dates": {"EH-1": "maybe"}}])
def test_choices_that_cannot_be_are_refused_in_words(choices):
    r = post("/api/plan", choices)
    assert r.status_code == 422 and r.json()["problems"][0]


def test_bad_tables_and_bad_requests_are_refused():
    r = client.post("/api/plan", json={"tables": {**TABLES, "work": "id\n1"}})
    assert r.status_code == 422 and "Missing" in r.json()["problems"][0]
    assert post("/api/ask", request={"college": "Nowhere", "work": "x", "needs": "policy", "hours": 4,
                                     "by": "2026-10-09"}).status_code == 422
    big = client.post("/api/plan", json={"tables": {**TABLES, "work": "x" * 400_000}})
    assert big.status_code == 413


def test_a_cell_too_long_to_read_is_refused_in_words():
    r = client.post("/api/plan", json={"tables": {**TABLES, "work": TABLES["work"].replace("Incident: lead", "x" * 140_000)}})
    assert r.status_code == 422 and "cannot be read" in r.json()["problems"][0]


def test_no_message_tells_one_college_about_an_incident_at_another():
    d = post("/api/plan").json()
    assert not [c["college"] for c in d["calls"] if c["kind"] == "move" and "urgent" in c["message"]]


def test_a_cell_cannot_become_a_formula_in_the_file():
    bad = {**TABLES, "work": TABLES["work"].replace("Security plan for next year", "=1+1")}
    d = client.post("/api/plan", json={"tables": bad}).json()
    assert ",'=1+1," in d["file"]


def test_the_opening_plan_is_ready_while_another_visitor_keeps_the_solver_busy(monkeypatch):
    opening = client.get("/api/sample").json()
    first = client.post("/api/plan", json={"tables": opening}).json()
    monkeypatch.setattr(main, "WAIT_SECONDS", 0.01)
    main.SOLVERS.acquire()
    try:
        again = client.post("/api/plan", json={"tables": opening})
        assert again.status_code == 200 and again.json() == first
    finally:
        main.SOLVERS.release()


def test_a_busy_server_says_so(monkeypatch):
    monkeypatch.setattr(main, "WAIT_SECONDS", 0.01)
    main.SOLVERS.acquire()
    try:
        assert post("/api/plan").status_code == 429
    finally:
        main.SOLVERS.release()
