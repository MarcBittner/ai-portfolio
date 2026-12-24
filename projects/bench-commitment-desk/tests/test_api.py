from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from benchdesk import schedule, sheets
from benchdesk.main import app
from benchdesk.models import Plan
from benchdesk.sample import SAMPLE

client = TestClient(app)


@pytest.fixture
def plan():
    return client.get("/api/sample").json()


def post(path, **body):
    return client.post(f"/api/{path}", json=body)


def test_the_guided_path(plan):
    """The walk in the README: the obvious yes breaks two renewals, the recommended one breaks none."""
    a = post("answer", plan=plan, ask_id="quillmoor").json()
    asked, best, behind = a["options"]
    assert [b["label"] for b in asked["broken"]] == ["Larkspur Hollow Mutual", "Tidewrack Mutual"]
    assert asked["added_cost"] == 140_000
    assert best["on_time"] and not best["broken"] and best["added_cost"] == 3_000
    assert not behind["on_time"]
    refused = post("commit", plan=plan, ask_id="quillmoor", option="asked")
    assert refused.status_code == 409 and "Larkspur" in refused.json()["detail"]
    after = post("commit", plan=plan, ask_id="quillmoor", option="best").json()
    assert "quillmoor" in [g["id"] for g in after["committed"]] and len(after["asks"]) == 3
    assert post("board", plan=after).json()["broken"] == 0


def test_leave_breaks_a_renewal_and_repair_brings_it_back(plan):
    plan["engineers"][0]["out_weeks"] = [1]
    assert post("board", plan=plan).json()["broken"] == 1
    r = post("repair", plan=plan).json()
    assert r["fixed"] and post("board", plan=r["plan"]).json()["broken"] == 0


def test_best_set_leaves_out_what_cannot_be_met(plan):
    b = post("best-set", plan=plan).json()
    assert sorted(b["take"]) == ["nettlebrook", "payments", "quillmoor"]
    assert post("board", plan=b["plan"]).json()["broken"] == 0


def test_two_visitors_do_not_touch_each_other(plan):
    other = {**plan, "asks": plan["asks"][1:]}
    with ThreadPoolExecutor(8) as pool:
        out = list(pool.map(lambda i: post("answer", plan=[plan, other][i % 2], ask_id="nettlebrook").json(), range(8)))
    assert all(x["headline"] == out[0]["headline"] for x in out)
    assert post("answer", plan=other, ask_id="quillmoor").status_code == 404
    assert client.get("/api/sample").json() == plan


def test_bad_plans_get_a_reason(plan):
    plan["engineers"][0]["hours"] = 400
    r = post("board", plan=plan)
    assert r.status_code == 422 and "Caio, hours: must be at most 60" in r.json()["detail"]
    circle = client.get("/api/sample").json()
    circle["committed"][0]["packages"][0]["after"] = ["Parallel run with the carrier"]
    assert "circle" in post("board", plan=circle).json()["detail"]
    assert client.post("/api/board", content=b"x" * 300_000).status_code == 413
    assert client.get("/api/nothing").status_code == 404


def test_sheets_round_trip(plan):
    s = post("sheets/export", plan=plan).json()
    back = post("sheets/import", start=plan["start"], **s)
    assert back.status_code == 200
    was, now = schedule.run(SAMPLE), schedule.run(Plan.model_validate(back.json()))
    assert [(g["customer"], g["finish"]) for g in was["engagements"]] == \
        [(g["customer"], g["finish"]) for g in now["engagements"]]
    assert now["engineers"][0]["cells"][0]["parts"][0]["hours"] == 30
    tabs = {k: v.replace(",", "\t") for k, v in s.items() if '"' not in v}
    assert post("sheets/import", start=plan["start"], **{**s, **tabs}).status_code == 200


def test_sheet_mistakes_name_the_line(plan):
    s = sheets.write(SAMPLE)
    lines = s["work"].splitlines()
    lines[2] = lines[2].replace(",80,Odalys", ",eighty,Odalys")
    r = post("sheets/import", start=plan["start"], bench=s["bench"], work="\n".join(lines))
    assert r.status_code == 422 and r.json()["detail"] == "Work line 3: hours 'eighty' is not a number"
    r = post("sheets/import", start=plan["start"], bench=s["bench"], work=s["work"].replace("Rohan", "Rohit"))
    assert "Rohit" in r.json()["detail"]
    r = post("sheets/import", start=plan["start"], bench="name,shoe\nAnn,4", work=s["work"])
    assert "'shoe' is not known" in r.json()["detail"]
