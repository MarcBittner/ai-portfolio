import math

from fastapi.testclient import TestClient

from liftdesk import estimator, method
from liftdesk.api import app, measured
from liftdesk.data import world

client = TestClient(app)


def one(change_id):
    return client.get(f"/api/measure/{change_id}").json()


def test_matched_measure_beats_before_and_after_across_a_search_update():
    changes = [c for c in world()["changes"] if 52 <= c["week"] <= 56]
    assert changes
    for c in changes:
        out = one(c["id"])
        assert abs(out["effect_pct"] - out["truth_pct"]) < 4
        assert abs(out["naive_pct"] - out["truth_pct"]) > 6


def test_range_holds_the_truth_about_as_often_as_it_says():
    hit = total = 0
    for seed in (1, 2, 3):
        w = world(seed)
        for c in w["changes"][:18]:
            out = method.measure(w["series"], c["pages"], c["week"], w["pool"])
            if out["status"] == "ok":
                total += 1
                hit += out["low_pct"] <= 100 * c["truth"] <= out["high_pct"]
    assert total >= 40
    assert hit / total >= 0.8


def test_no_number_when_the_data_cannot_carry_one():
    assert "already moving" in one("r19")["reason"]
    assert "5 changed pages" in one("r20")["reason"]
    assert one("r21")["provisional"] is True
    assert "effect_pct" not in one("r19")
    assert client.get("/api/measure/nope").status_code == 404


def test_predictions_use_only_releases_measured_before():
    rows = client.get("/api/history").json()["backtest"]
    weeks = {m["id"]: m["week"] for m in measured()}
    assert rows
    for row in rows:
        assert row["used"] and all(weeks[u] + method.POST_MAX <= weeks[row["id"]] for u in row["used"])


def test_ranking_orders_by_return_and_refuses_an_unknown_kind():
    body = {"value_per_click": 1.5, "actions": [
        {"name": "speed", "type": "page_speed", "clicks_per_week": 4000, "cost": 3000},
        {"name": "translations", "type": "translation_refresh", "clicks_per_week": 4000, "cost": 3000},
    ]}
    rows = client.post("/api/rank", json=body).json()["rows"]
    assert [r["name"] for r in rows] == ["translations", "speed"]
    assert rows[0]["value_low"] <= rows[0]["value"] <= rows[0]["value_high"]
    history = [{"type": "faq_block", "log_effect": math.log1p(0.02), "log_se": 0.02}] * 5
    assert estimator.predict(history, "page_speed") is None


def test_own_csv_is_measured_and_a_bad_line_is_named():
    text = client.get("/api/sample.csv").text
    week = next(c["week"] for c in world()["changes"] if c["id"] == "r06")
    out = client.post("/api/own", json={"csv": text, "change_week": week}).json()
    assert out["effect_pct"] == one("r06")["effect_pct"]
    bad = client.post("/api/own", json={"csv": "page,week,clicks,changed\n/a,1,x,1", "change_week": 20})
    assert bad.status_code == 422 and "line 2: clicks" in bad.json()["detail"]
    early = client.post("/api/own", json={"csv": text, "change_week": 0}).json()
    assert early["status"] == "no_number"
