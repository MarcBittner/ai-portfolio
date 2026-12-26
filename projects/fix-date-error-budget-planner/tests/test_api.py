from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from fixplan.main import app

client = TestClient(app)
HEAD = "id,client,title,rank,date,downtime,hours,shares_restart,prevents\n"


@pytest.fixture
def week():
    return client.get("/api/sample").json()


def states(week):
    return {c["id"]: c["state"] for c in client.post("/api/plan", json=week).json()["changes"]}


def test_a_step_saves_the_date_and_an_incident_takes_another_away(week):
    assert states(week)["K1"] == "late"
    got = client.post("/api/options", json={"week": week, "change": "K1"}).json()["options"][0]
    assert got["helps"] and states(got["week"])["K1"] == "planned"
    hit = {**got["week"], "incidents": [*week["incidents"], {"client": "grants", "date": week["start"], "minutes": 4}]}
    after = states(hit)
    assert after["K1"] == "planned" and after["K4"] == "missed"
    back = client.post("/api/options", json={"week": hit, "change": "K4"}).json()["options"][0]
    assert back["label"] == "Use the reserve for Grants intake" and states(back["week"])["K4"] == "planned"


def test_visitors_do_not_see_each_other(week):
    empty = {**week, "changes": []}
    with ThreadPoolExecutor(8) as pool:
        sizes = list(pool.map(lambda w: len(client.post("/api/plan", json=w).json()["changes"]), [week, empty] * 8))
    assert sizes == [len(week["changes"]), 0] * 8


def test_pasted_rows_replace_the_changes(week):
    text = HEAD + f"Z9,Claims portal,Router firmware,High,{week['start']},5,2,yes,\n"
    got = client.post("/api/changes", json={"week": week, "text": text}).json()
    assert [(c["id"], c["client"], c["shares_restart"]) for c in got["changes"]] == [("Z9", "claims", True)]


@pytest.mark.parametrize("rows, said", [
    ("Z9,Nowhere,x,high,2026-03-01,5,2,,\n", "Line 2: no client is called 'Nowhere'"),
    ("Z9,claims,x,high,2026-03-01,lots,2,,\n", "Line 2: downtime"),
    ("Z9,claims,x,high,,5,2,,\n", "day it was found"),
    ("Z9,claims,x,high,2026-03-01,5,2,,\n" * 2, "share one change id"),
    ("", "no rows"),
])
def test_a_wrong_row_is_named_and_nothing_is_taken(week, rows, said):
    r = client.post("/api/changes", json={"week": week, "text": HEAD + rows})
    assert r.status_code == 422 and said in r.json()["detail"]


def test_paste_without_column_names(week):
    r = client.post("/api/changes", json={"week": week, "text": "hello"})
    assert r.status_code == 422 and "must name the columns" in r.json()["detail"]


def test_bad_input_is_refused_in_words(week):
    week["clients"][0]["freeze_from"] = week["start"]
    r = client.post("/api/plan", json=week)
    assert r.status_code == 422 and "clients, row 1: a freeze needs both" in r.json()["detail"]
    assert client.post("/api/options", json={"week": client.get("/api/sample").json(), "change": "x"}).status_code == 404
    assert client.post("/api/plan", content="x" * 200_001).status_code == 413


def test_a_full_list_still_gets_an_answer(week):
    row = week["changes"][1]
    week["changes"] = [{**row, "id": f"n{i}", "client": week["clients"][i % 5]["id"], "hours": 1 + i % 4,
                        "downtime": i % 9} for i in range(40)]
    got = client.post("/api/plan", json=week).json()
    assert got["broken"] == [] and len(got["changes"]) == 40


def test_a_date_far_away_is_refused_in_words(week):
    week["changes"][0]["date"] = "9999-12-31"
    r = client.post("/api/plan", json=week)
    assert r.status_code == 422 and "between 2000 and 2100" in r.json()["detail"]


@pytest.mark.parametrize("rows, field, value, said", [
    ("clients", "slo", 200, "clients, row 1, availability target: must be at most 99.999."),
    ("clients", "notice_days", 1.5, "clients, row 1, notice: must be a whole number."),
    ("changes", "title", "", "changes, row 1, name: must not be empty."),
    ("changes", "downtime", -1, "changes, row 1, downtime: must be at least 0."),
    ("incidents", "date", "", "outages, row 1, day: is not a date."),
])
def test_a_wrong_value_is_named_as_on_the_page(week, rows, field, value, said):
    week[rows][0][field] = value
    assert client.post("/api/plan", json=week).json()["detail"] == said


def test_a_note_to_a_client_names_no_engineer(week):
    week["changes"].append({**week["changes"][3], "id": "K12", "title": "Second kernel update", "hours": 9})
    text = "\n".join(n["text"] for n in client.post("/api/plan", json=week).json()["notes"])
    assert "Engineer" not in text and "another client" not in text
    assert "you need 2 days' notice" in text and "no engineer with access is free for long enough" in text
