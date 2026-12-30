from fastapi.testclient import TestClient

from weekdesk import own
from weekdesk.api import app
from weekdesk.data import accounts
from weekdesk.score import plan, score

client = TestClient(app)


def test_the_week_takes_the_most_valuable_hour_first_and_beats_biggest_first():
    out = client.get("/api/plan?hours=20").json()
    rates = [a["per_hour"] for a in out["picked"]]
    assert rates[0] == max(score(a)["per_hour"] for a in accounts())
    assert out["total"]["hours"] <= 20
    assert out["total"]["expected"] > out["biggest_first"]["expected"]


def test_more_hours_never_shrink_the_plan_value():
    values = [plan(list(accounts()), h)["total"]["expected"] for h in (5, 10, 20, 40, 60)]
    assert values == sorted(values)


def test_a_stale_deal_scores_lower():
    a = {**next(a for a in accounts() if a["stage"] == "Proposal"), "last_touch_days": 3}
    assert score({**a, "last_touch_days": 60})["chance"] < score(a)["chance"]


def test_forecast_without_flagged_deals_is_smaller():
    all_, clean = (client.get(f"/api/forecast?clean_only={v}").json() for v in ("false", "true"))
    assert clean["pipeline"] < all_["pipeline"]
    assert all_["flagged_count"] == clean["flagged_count"] > 0
    assert all_["coverage"] == round(all_["pipeline"] / all_["gap"], 1)


def test_an_account_has_a_play_that_matches_its_product():
    out = client.get("/api/account/a000").json()
    assert out["product"].lower() in out["play"]["email"]
    assert len(out["play"]["questions"]) == 5
    assert client.get("/api/account/nope").status_code == 404


def test_own_list_is_ranked_and_bad_input_names_line_and_column():
    out = client.post("/api/own", json={"csv": own.SAMPLE, "hours": 10}).json()
    assert out["picked"] and out["flagged"][0]["account"] == "Harbour Vets"
    for bad, say in [
        (own.SAMPLE.replace("80,Proposal", "eighty,Proposal"), "line 2, column seats"),
        (own.SAMPLE.replace("Proposal", "Maybe"), "line 2, column stage"),
        (own.SAMPLE.replace("80,Proposal", "nan,Proposal"), "line 2, column seats"),
        ("name,size\nx,1", "lacks the column account"),
    ]:
        r = client.post("/api/own", json={"csv": bad, "hours": 10})
        assert r.status_code == 422 and say in r.json()["detail"], bad


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Guided tour" in client.get("/").text
