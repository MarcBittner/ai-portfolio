from fastapi.testclient import TestClient

from lakedesk.main import app

BEDS = "hospital_beds"
MAP = {"beds_available": "beds_available_staffed"}


def act(web, steps, **step):
    return web.post("/api/act", json={"table": BEDS, "steps": steps, "step": {"table": BEDS} | step})


def test_guided_path_survives_a_restart():
    # Two servers one after the other: the second has never seen this visitor.
    with TestClient(app) as web:
        steps = first_half(web)
    with TestClient(app) as web:
        second_half(web, steps)


def first_half(web):
    s = web.post("/api/suggest", json={}).json()
    assert s["mapping"] == MAP
    assert web.post("/api/trials", json={"mapping": MAP}).json()["advice"]["option"] == "rewrite"
    r = act(web, [], op="repair", option="rewrite", mapping=MAP, stop_during=3).json()
    assert r["queue"][0]["kind"] == "unfinished" and r["detail"]["journal"]["files"][2]["state"] == "started"
    assert r["detail"]["queries"][0]["result"]["rows"] == []
    return r["steps"]


def second_half(web, steps):
    done = act(web, steps, op="resume").json()
    assert done["result"] == {"kept": 2, "written": 2}
    assert len(done["detail"]["queries"][0]["result"]["rows"]) == 10
    assert "b/landing/hospital_beds.yaml" in done["detail"]["diff"]
    back = act(web, done["steps"], op="undo").json()
    assert back["detail"]["queries"][0]["result"]["rows"] == [] and back["detail"]["diff"] == ""


def test_runs_held_back_are_not_called_missing():
    with TestClient(app) as web:
        r = act(web, [], op="repair", option="hold").json()
        row = next(q for q in r["queue"] if q["name"] == BEDS)
        assert row["held"] is True and row["hours_old"] == 12.7
        assert "held back" in row["text"]
