import json

import pytest
from fastapi.testclient import TestClient

from nightcover.main import app

c = TestClient(app)


@pytest.fixture
def s():
    return c.get("/api/sample").json()


def test_health_and_page():
    assert c.get("/health").status_code == 200
    assert "Event night cover" in c.get("/").text


def test_plan_then_absence_then_repair(s):
    first = c.post("/api/plan", json={"scenario": s}).json()
    assert first["result"]["at_risk"] < first["before"]["at_risk"]
    gone = next(m for m in first["moves"] if "desk" in m["person"] and m["shift"] in ("late", "later"))
    s["absences"] = [{"person": gone["person"], "day": gone["day"], "days": 1}]
    again = c.post("/api/plan", json={"scenario": s, "adopted": first["moves"]}).json()
    assert again["changes"]


def test_the_server_keeps_nothing_between_two_visitors(s):
    other = json.loads(json.dumps(s))
    other["settings"]["budget"] = 0
    a = c.post("/api/plan", json={"scenario": s}).json()
    b = c.post("/api/plan", json={"scenario": other}).json()
    assert b["result"]["cost"] == 0 and a["result"]["cost"] > 0
    assert c.get("/api/sample").json() == s


@pytest.mark.parametrize("change, words", [
    ({"week": "2027-02-09"}, "Monday"),
    ({"events": [{"day": 1, "name": "x", "site": "x", "city": "Paris", "doors": "18:00", "start": "19:00",
                  "end": "21:00", "people": 5}]}, "Los Angeles"),
])
def test_wrong_input_is_said_in_words(s, change, words):
    r = c.post("/api/evaluate", json={"scenario": {**s, **change}})
    assert r.status_code == 422 and words in r.json()["detail"]


def test_a_move_for_an_unknown_person_is_refused(s):
    r = c.post("/api/evaluate", json={"scenario": s, "moves": [{"person": "nobody", "day": 1, "shift": "late"}]})
    assert r.status_code == 422 and "nobody" in r.json()["detail"]


def test_tables_can_be_read_back(s):
    t = c.post("/api/tables", json={"scenario": s}).json()
    back = c.post("/api/read", json={"scenario": s, **t}).json()
    assert back["events"] == s["events"] and back["people"] == s["people"] and back["incidents"] == s["incidents"]


@pytest.mark.parametrize("which, text, words", [
    ("people", "id,team,city,days,start,end,rate,movable\nA,desk,Los Angeles,Mon,8am,17:00,40,yes", "Roster, line 2"),
    ("people", "id,team\nA,desk", "city"),
    ("people", "", "Roster"),
    ("events", "day,name,site,city,doors,start,end,people\nTue,Show,Hall,Los Angeles,18:00,19:30,22:00,many",
     "Events, line 2"),
    ("incidents", "title,day,time,city,needs,minutes\nX,Tue,18:00,Los Angeles,wizard,30", "Incidents, line 2"),
])
def test_a_bad_table_names_the_line(s, which, text, words):
    t = c.post("/api/tables", json={"scenario": s}).json()
    r = c.post("/api/read", json={"scenario": s, **t, which: text})
    assert r.status_code == 422 and words in r.json()["detail"]


def test_too_much_is_refused(s):
    assert c.post("/api/read", content="x" * 400_000).status_code == 413


def test_closers_and_replay_answer(s):
    moves = c.post("/api/plan", json={"scenario": s}).json()["moves"]
    assert len(c.post("/api/closers", json={"scenario": s, "moves": moves}).json()["options"]) >= 3
    r = c.post("/api/replay", json={"scenario": s, "moves": moves}).json()
    assert r["after"]["idle"] < r["before"]["idle"]
    assert (r["before"]["during"], r["before"]["in_time"], r["after"]["in_time"]) == (11, 1, 9)
