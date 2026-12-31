from fastapi.testclient import TestClient

from desk import engine
from desk.api import app
from desk.data import BY_ID

c = TestClient(app)


def post(**kw):
    r = c.post("/api/plan", json=kw)
    assert r.status_code == 200
    return r.json()


def test_reclaiming_unused_licences_saves_the_launch_date():
    before, after = post(), post(reclaim=True)
    assert not before["holds"] and before["late"]
    assert after["holds"] and after["freed_k"] > 0 and not after["late"]


def test_order_capacity_and_money_are_respected():
    for budget in (500, 800, 1000, 1600):
        for leads in (1, 3, 6):
            p = engine.plan(budget, leads, 6, False, set())
            for i, x in p["placed"].items():
                assert all(p["placed"][d]["end"] < x["start"] for d in BY_ID[i]["after"])
            assert all(sum(x["start"] <= q <= x["end"] for x in p["placed"].values()) <= leads for q in range(8))
            assert all(s <= budget for s in p["spent_k"])


def test_taking_out_a_request_takes_out_what_depends_on_it():
    p = post(dropped=["erp"])
    assert {"erp", "p2p", "fpa", "vendor"} <= set(p["left_out"])


def test_a_passed_notice_date_saves_nothing():
    for row in post()["contracts"]:
        assert row["missed"] == (row["days_left"] < 0)
        if row["missed"]:
            assert row["save_k"] == 0


def test_page_and_health():
    assert c.get("/health").json() == {"ok": True}
    assert "Reclaim unused licences" in c.get("/").text
