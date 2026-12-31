from fastapi.testclient import TestClient

from ifplan.data import MT, sample
from ifplan.main import app
from ifplan.plan import PAIR, read_csv, schedule, to_csv

client = TestClient(app)
BASE = {"engineers": 9, "weeks": 44, "freeze": 6, "seats": 4, "review_weeks": 2}


def plan(**change):
    return schedule(sample(), **{**BASE, **change})


def test_schedule_respects_dependencies_and_review_seats():
    rows = {r["id"]: r for r in sample()}
    result = plan()
    items = {i["id"]: i for i in result["items"]}
    for i in items.values():
        for d in rows[i["id"]]["depends_on"]:
            assert items[d]["live"] < i["start"]
        assert i["built"] - i["start"] + 1 >= i["effort"] / (PAIR * 3.5)
        assert i["live"] >= i["built"] + BASE["review_weeks"]
    for week in range(1, result["finish_week"] + 1):
        assert sum(i["live"] - BASE["review_weeks"] < week <= i["live"] for i in items.values()) <= BASE["seats"]


def test_review_seats_bind_before_engineers():
    now = plan()["in_time"]
    assert plan(seats=6)["in_time"] - now > plan(engineers=11)["in_time"] - now


def test_the_tour_reaches_the_date():
    assert plan()["in_time"] < plan(seats=8)["in_time"] < plan(seats=8, edge=True)["in_time"] == plan()["mandatory"]


def test_translation_never_reaches_a_consumer_that_needs_every_field():
    rows = {r["id"]: r for r in sample()}
    done = [i["id"] for i in plan(edge=True)["items"] if i["translated"]]
    assert done and all(rows[i]["message"] in MT and not rows[i]["needs_full_data"] for i in done)


def test_api_answers_the_sample_and_a_pasted_copy_alike():
    first = client.post("/api/plan", json=BASE).json()
    again = client.post("/api/plan", json={**BASE, "csv": to_csv(sample())}).json()
    assert first["plan"] == again["plan"] and first["plan"]["mandatory"] == 75
    assert read_csv(to_csv(sample())) == sample()


def test_wrong_input_names_the_field():
    for body, word in [
        ({"engineers": 0}, "engineers"),
        ({"freeze": 20, "weeks": 10}, "freeze"),
        ({"csv": "id,source\n1,a"}, "target"),
        ({"csv": "id,source,target,style,message,effort_days\nA,x,y,fax,MT103,5"}, "Line 2, style"),
        ({"csv": "id,source,target,style,message,effort_days,depends_on\nA,x,y,sync REST,MT103,5,B\nB,x,y,sync REST,MT103,5,A"}, "circle"),
    ]:
        r = client.post("/api/plan", json=body)
        assert r.status_code == 422 and word in r.json()["detail"], r.json()
