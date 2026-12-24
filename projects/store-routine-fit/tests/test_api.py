from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from routinefit.main import app

client = TestClient(app)


@pytest.fixture
def sc():
    return client.get("/api/sample").json()


def advised(sc):
    r = client.post("/api/advice", json=sc)
    assert r.status_code == 200, r.text
    return {p["store"]: p for p in r.json()["picks"]}, r.json()


def test_advice_changes_with_the_two_inputs(sc):
    picks, first = advised(sc)
    assert picks["Queen Street, Toronto"]["option"] == "hold"
    assert "28 paid hours" in picks["Queen Street, Toronto"]["reason"]
    picks, funded = advised({**sc, "hours_budget": 28})
    assert picks["Queen Street, Toronto"]["option"] == "add_shift"
    assert funded["totals"]["net"] > first["totals"]["net"]
    picks, _ = advised({**sc, "live_within_days": 0})
    assert picks["Canyon Avenue flagship"]["option"] == "half_floor"
    assert picks["Oak Creek Center"]["option"] == "hold"


def test_the_gate_works_it_out_again_and_refuses(sc):
    picks = {k: v["option"] for k, v in advised(sc)[0].items()}
    ok = client.post("/api/release", json={"scenario": sc, "picks": picks})
    assert ok.status_code == 200 and len(ok.json()["cards"]) == 7
    assert "RFID count of the sales floor" in ok.json()["csv"]

    picks["Canyon Avenue flagship"] = "as_is"
    no = client.post("/api/release", json={"scenario": sc, "picks": picks})
    assert no.status_code == 409
    assert [r["store"] for r in no.json()["refused"]] == ["Canyon Avenue flagship"]

    picks["Canyon Avenue flagship"] = "handheld"
    picks["Queen Street, Toronto"] = "add_shift"
    over = client.post("/api/release", json={"scenario": sc, "picks": picks})
    assert over.status_code == 409 and "28 extra hours" in over.json()["problems"][0]


def plan(sc, name, **kw):
    s = next(s for s in sc["stores"] if s["name"] == name)
    body = {"store": s, "routine": sc["routine"], "assumptions": sc["assumptions"]}
    return client.post("/api/plan", json=body | {"day": "truck"} | kw)


def test_day_plan_shows_the_break_and_the_recovery(sc):
    broken = plan(sc, "Canyon Avenue flagship").json()
    assert not broken["holds"]
    count = next(s for s in broken["steps"] if s["id"] == "count")
    assert count["start"] is None and "more short orders" in count["lost"]
    assert next(s for s in broken["steps"] if s["id"] == "fill_am")["stale"] == [count["name"]]
    fixed = plan(sc, "Canyon Avenue flagship", option="handheld").json()
    assert fixed["fits"]
    worst = plan(
        sc, "Canyon Avenue flagship", option="handheld", bad="call_out", person="Trained 1"
    ).json()
    assert worst["holds"] and next(p for p in worst["people"] if p["absent"])["parts"] == []


@pytest.mark.parametrize(
    "change",
    [{"option": "nope"}, {"bad": "call_out", "person": "Nobody"}, {"day": "weekend", "bad": "truck_late"}],
)
def test_plan_refuses_what_does_not_exist(sc, change):
    r = plan(sc, "Harbor Mall", **change)
    assert r.status_code == 422 and r.json()["problems"]


def test_csv_round_trip_and_bad_lines(sc):
    text = client.post("/api/stores/export", json=sc["stores"]).text
    assert client.post("/api/stores/import", content=text).json() == sc["stores"]
    tabs = "\n".join("\t".join(line.split(",")) for line in text.splitlines()[:1])
    assert client.post("/api/stores/import", content=tabs).json()["problems"] == [
        "there is no store below the header line"
    ]
    bad = client.post("/api/stores/import", content=text.replace("lead 08:00-16:30", "boss 8-4", 1))
    assert bad.status_code == 422 and "line 2" in bad.json()["problems"][0]
    assert "boss 8-4" in bad.json()["problems"][0]
    for junk in (b"", b"\xff\xfe\x00", b"a,b\n1,2"):
        assert client.post("/api/stores/import", content=junk).status_code == 422


def test_impossible_input_is_explained(sc):
    def problem(change):
        change(sc)
        r = client.post("/api/advice", json=sc)
        assert r.status_code == 422
        return " ".join(r.json()["problems"])

    fill = next(s for s in sc["routine"]["steps"] if s["id"] == "fill_am")
    count = next(s for s in sc["routine"]["steps"] if s["id"] == "count")
    assert "circle" in problem(lambda _: count.update(after=["fill_am"]) or fill)
    count.update(after=[])
    assert "earliest start" in problem(lambda s: s["stores"][0].update(earliest_start="09:00"))
    sc["stores"][0].update(earliest_start="05:00")
    assert problem(lambda s: s["stores"][1].update(handhelds=None)).startswith("Harbor Mall, handhelds")


def test_a_full_roster_can_still_be_checked(sc):
    # Sixteen shifts is the limit, so "add a shift" has nothing to try and must say so.
    store = sc["stores"][0]
    store["roster_weekday"] = "; ".join(["associate 08:00-16:30"] * 15 + ["lead 08:00-16:30"])
    body = {"store": store, "routine": sc["routine"]}
    r = client.post("/api/store", json=body)
    assert r.status_code == 200 and r.json()["status"] == "no"
    assert not next(o for o in r.json()["options"] if o["id"] == "add_shift")["passes"]


def test_oversized_body_is_refused():
    assert client.post("/api/stores/import", content="x" * 200_001).status_code == 413


def test_two_visitors_do_not_see_each_other(sc):
    other = {**sc, "stores": [{**sc["stores"][1], "handhelds": 0}]}
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda i: advised(sc if i % 2 else other)[0], range(8)))
    for i, picks in enumerate(got):
        assert len(picks) == (9 if i % 2 else 1)
        assert (picks["Harbor Mall"]["option"] == "as_is") == bool(i % 2)


def test_own_step_is_planned_like_any_other(sc):
    sc["routine"]["steps"].append(
        {"id": "visual", "name": "=Window change", "driver": "fixed", "fixed_minutes": 60,
         "start_from": {"anchor": "open", "minutes": 0},
         "finish_by": {"anchor": "close", "minutes": 0}}
    )  # fmt: skip
    sc["stores"] = sc["stores"][1:2]
    r = client.post("/api/release", json={"scenario": sc, "picks": {"Harbor Mall": "as_is"}})
    assert r.status_code == 200 and "'=Window change" in r.json()["csv"]
