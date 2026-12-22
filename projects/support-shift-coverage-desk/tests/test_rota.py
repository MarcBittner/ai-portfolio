from fastapi.testclient import TestClient

from rota import engine
from rota.api import app

client = TestClient(app)


def test_every_shift_has_lunch_two_breaks_and_daily_phone_time():
    for plan in engine.week().values():
        for p in plan:
            kinds = list(p["slots"].values())
            assert (len(kinds), kinds.count("lunch"), kinds.count("break"), kinds.count("phone")) == (34, 2, 2, 20)


def test_week_meets_phone_minimum_and_demand():
    plans = engine.week()
    assert min(engine.phone_hours(plans).values()) >= 25
    assert all(not engine.gaps(p) for p in plans.values())


def test_holiday_load_is_shared_and_leave_is_respected():
    r = engine.holiday_rota()
    assert set(r["count"].values()) == {3}
    assert not any(row["back_to_back"] or row["short"] for row in r["rows"])
    out = engine.holiday_rota({"2027-11-25": ["Ana", "Ben"]})
    assert not {"Ana", "Ben"} & set(out["rows"][6]["on"])


def test_start_change_is_refused_only_when_phones_get_shorter():
    refused = engine.change_start("Mon", "Gus", 8)
    assert not refused["approved"] and refused["worse"]
    assert engine.change_start("Mon", "Ana", 11)["approved"]


def test_surge_adds_the_people_asked_for_or_says_where_it_cannot():
    base = engine.week()["Tue"]
    out = engine.surge("Tue", 14, 16, 2)
    for s in range(56, 64):
        added = sum(p["slots"].get(s) == "phone" for p in out["plan"]) - sum(p["slots"].get(s) == "phone" for p in base)
        assert added == 2 or engine.clock(s) in out["short_slots"]


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.get("/api/schedule").json()["under_minimum"] == []
    assert client.post("/api/surge", json={"day": "Mon", "from_hour": 15, "to_hour": 14, "extra": 1}).status_code == 422
