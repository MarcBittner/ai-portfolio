import re

import pytest
from fastapi.testclient import TestClient

from pagergate import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.setattr(main, "model", None)


@pytest.fixture
def board():
    s = client.get("/api/sample").json()
    return {"services": s["services"], "roster": s["roster"]}


def replay(board):
    r = client.post("/api/replay", json=board)
    assert r.status_code == 200, r.text
    return r.json()


def by_name(board, name):
    return next(s for s in board["services"] if s["name"] == name)


def accept(board, name, incident):
    s = by_name(board, name)
    got = client.post("/api/suggest", json={"service": s, "incident": incident}).json()
    assert got["trial"], got
    s["terraform"] += "\n" + got["terraform"]
    return got


def test_the_shipped_quarter(board):
    b = replay(board)
    late = [i["id"] for s in b["services"] for i in s["incidents"] if i["status"] != "paged"]
    assert sorted(late) == ["INC-2107", "INC-2118", "INC-2125", "INC-2149", "INC-2152"]
    # The replay has to agree with the record: where the monitor told people, it pages no later than they were told,
    # and where a community had to call, no page came before the call.
    for s in b["services"]:
        for i in s["incidents"]:
            if i["reported_by"] == "monitor":
                assert i["minutes"] <= i["phone_minutes"]
            else:
                assert i["minutes"] is None or i["minutes"] > i["phone_minutes"]
    assert b["plan"]["take"] == ["time-clock", "dev-environments"]


def test_lowering_the_threshold_buys_the_page_with_false_ones(board):
    s = by_name(board, "med-pass")
    s["terraform"] = s["terraform"].replace("> 10", "> 5").replace("critical = 10", "critical = 5")
    r = by_name(replay(board), "med-pass")
    assert next(i for i in r["incidents"] if i["id"] == "INC-2107")["minutes"] is not None
    assert "noise" in {x["kind"] for x in r["blockers"]}


def test_the_guided_path_makes_the_service_ready_and_changes_the_plan(board):
    accept(board, "med-pass", "INC-2107")
    accept(board, "med-pass", "INC-2152")
    b = replay(board)
    assert by_name(b, "med-pass")["ready"]
    # 9 + 4 + 12 = 25 h do not fit in 24, and 9 + 12 = 21 is the most that does.
    assert b["plan"]["take"] == ["med-pass", "dev-environments"]
    assert "25 h" in b["plan"]["left"]["time-clock"]
    board["roster"]["hours"] = 25
    assert len(replay(board)["plan"]["take"]) == 3


def test_every_missed_incident_has_a_rule_based_fix(board):
    for name, inc in (("pharmacy-interface", "INC-2118"), ("shift-scheduler", "INC-2125"),
                      ("shift-scheduler", "INC-2149")):
        accept(board, name, inc)
    b = replay(board)
    assert by_name(b, "pharmacy-interface")["ready"] and by_name(b, "shift-scheduler")["ready"]


def test_removing_the_resident_from_the_alert_clears_charting(board):
    s = by_name(board, "charting-api")
    s["terraform"] = s["terraform"].replace(" by {resident_id}", "").replace("of resident {{resident_id.name}} ", "")
    assert by_name(replay(board), "charting-api")["ready"]


def test_one_broken_file_does_not_take_the_board_down(board):
    by_name(board, "time-clock")["terraform"] = 'resource "x" {'
    b = replay(board)
    assert not by_name(b, "time-clock")["ready"] and b["plan"]["take"] == ["dev-environments"]
    assert "not valid Terraform" in by_name(b, "time-clock")["blockers"][0]["text"]


def test_chart_shows_the_group_that_failed(board):
    accept(board, "med-pass", "INC-2107")
    s = by_name(board, "med-pass")
    c = client.post("/api/chart", json={"service": s, "incident": "INC-2107", "monitor": "med_pass_inc_2107"}).json()
    assert c["groups"][0]["name"] == "west" and len(c["groups"]) == 4
    assert c["start"] < c["alerts"][0]["at"] < c["reported"]


def own_board():
    e = client.get("/api/example").json()
    service = {k: e[k] for k in ("name", "tier", "hours", "terraform")}
    return {"services": [service], "own": {"metrics": e["metrics"], "incidents": e["incidents"]},
            "roster": {"sre": 4, "borrowed": 0, "hours": 24, "nights_per_month": 1}}


def test_own_data_goes_through_the_same_replay():
    b = own_board()
    first = replay(b)["services"][0]
    # Site b waits 600 s and site a 60 s: the average is 330 and the limit 400.
    assert first["incidents"][0]["status"] == "missed" and "330" in first["incidents"][0]["monitors"][0]["why"]
    b["services"][0]["terraform"] = b["services"][0]["terraform"].replace("results} >", "results} by {site} >")
    # avg of 10 per site: 60 + 54 n > 400 from the 7th bad minute on.
    assert replay(b)["services"][0]["incidents"][0]["minutes"] == 7


@pytest.mark.parametrize("part, old, new, says", [
    ("metrics", "60,gauge", "many,gauge", "line 2"),
    ("metrics", "time,metric", "when,metric", "time"),
    ("metrics", "2026-09-14 09:00", "yesterday", "yesterday"),
    ("metrics", "60,gauge", "nan,gauge", "line 2"),
    ("incidents", "11:30", "10:00", "line 2"),
    ("incidents", "lab-results", "other", "other"),
    ("incidents", "11:30", "23:00", "stop before"),
])
def test_bad_own_data_is_refused_with_the_line(part, old, new, says):
    b = own_board()
    b["own"][part] = b["own"][part].replace(old, new, 1)
    r = client.post("/api/replay", json=b)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_a_visitor_s_edit_is_seen_by_nobody_else(board):
    changed = {**board, "services": [{**s, "terraform": ""} for s in board["services"]]}
    assert replay(changed)["plan"]["take"] == []
    assert replay(board)["plan"]["take"] == ["time-clock", "dev-environments"]


def test_the_note_repeats_the_decision(board):
    text = client.post("/api/note", json=board).text
    assert "**time-clock, dev-environments**" in text
    assert re.search(r"med-pass: not ready", text) and "INC-2152" in text


def test_a_huge_request_is_refused():
    assert client.post("/api/replay", content=b" " * (main.MAX_BODY + 1)).status_code == 413
