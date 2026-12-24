from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from lakedesk.main import app

BEDS = "hospital_beds"
MAP = {"beds_available": "beds_available_staffed"}


@pytest.fixture(scope="module")
def web():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def act(web, steps, **step):
    return web.post("/api/act", json={"table": step.get("table", BEDS), "steps": steps, "step": {"table": BEDS} | step})


def test_first_screen_ranks_the_silent_table_above_the_only_alarm(web):
    assert web.get("/health").json() == {"ok": True}
    q = web.post("/api/view", json={}).json()["queue"]
    assert [(r["name"], r["kind"], r["late"]) for r in q] == [
        ("hospital_beds", "silent", False), ("resource_requests", "loud", False),
        ("shelter_checkins", "unseen", False), ("road_closures", "late", True)]


def test_refused_steps_say_why(web):
    r = act(web, [], op="repair", option="rerun", mapping=MAP)
    assert r.status_code == 422 and "failed its trial" in r.json()["error"]
    assert act(web, [], op="resume").status_code == 422
    assert act(web, [], op="terraform", text="nonsense {").status_code == 422
    assert act(web, [], op="batch", text="x" * 200_001).json()["error"].startswith("That text is too long")
    assert web.post("/api/view", json={"table": "../etc"}).status_code == 422
    assert web.post("/api/trials", json={"mapping": {"beds_available": "x"}}).status_code == 422
    assert web.post("/api/view", content=b"x" * 1_600_000).status_code == 413


def test_safe_repairs_touch_only_the_added_column(web):
    r = web.post("/api/safe", json={}).json()
    assert r["ran"] == ["shelter_checkins"]
    assert {q["name"]: q["kind"] for q in r["queue"]}["shelter_checkins"] == "none"
    assert web.post("/api/safe", json={"steps": r["steps"]}).json()["ran"] == []


def test_editing_the_table_changes_the_verdict(web):
    tf = web.post("/api/view", json={"table": "road_closures"}).json()["detail"]["terraform"]
    r = act(web, [], op="terraform", table="road_closures", text=tf.replace('"6"', '"12"')).json()
    assert r["detail"]["status"]["kind"] == "none"


def test_visitors_do_not_see_each_other(web):
    def one(i):
        text = f"hospital_id,region,beds_available\nH01,Coastal,{i}\n"
        r = act(web, [], op="batch", text=text).json()
        return r["detail"]["queries"][1]["result"]["rows"]
    with ThreadPoolExecutor(6) as pool:
        assert list(pool.map(one, range(6))) == [[["Coastal", i]] for i in range(6)]


@pytest.mark.parametrize("old,new,says", [
    ('"hospital_beds"\n', '"other"\n', "keep the name"), ('= "hospital_id"\n    fresh', '= "zzz"\n    fresh', "row_key")])
def test_a_definition_that_loses_the_table_is_refused(web, old, new, says):
    tf = web.post("/api/view", json={}).json()["detail"]["terraform"]
    assert old in tf
    r = act(web, [], op="terraform", text=tf.replace(old, new))
    assert r.status_code == 422 and says in r.json()["error"]


def test_an_edit_that_breaks_a_query_is_not_called_right(web):
    tf = web.post("/api/view", json={}).json()["detail"]["terraform"]
    r = act(web, [], op="terraform", text=tf.replace('"beds_available"', '"beds_available_staffed"')).json()
    assert r["detail"]["status"]["kind"] == "loud" and "beds_available" in r["detail"]["status"]["text"]


@pytest.mark.parametrize("op,says", [("batch", "Paste at least one record"), ("terraform", "Expected exactly one"),
                                     ("repair", "Unknown repair")])
def test_an_empty_step_is_explained(web, op, says):
    r = act(web, [], op=op)
    assert r.status_code == 422 and says in r.json()["error"]


def test_only_the_runs_that_lost_the_column_are_counted(web):
    # The last sample run only gained a column. The pasted run is the one that lost "people".
    r = act(web, [], op="batch", table="shelter_checkins", text="shelter_id,county,headcount\nS01,Alder,120\n").json()
    assert "people is gone from 1 of 9 runs" in r["detail"]["status"]["text"]
