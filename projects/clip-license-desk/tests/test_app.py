from fastapi.testclient import TestClient

from clipdesk import checks, desk
from clipdesk.api import app
from clipdesk.data import history

client = TestClient(app)
CLIP = {"category": "pets", "seconds": 30, "vertical": True, "followers": 5000, "early_shares": 300, "fee": 100, "rpm": 2.0}


def score(**kw):
    return client.post("/api/score", json={**CLIP, **kw}).json()


def test_the_fee_decides_between_license_offer_less_and_pass():
    base = score(fee=0)
    low, mid = base["revenue"]["low"], base["revenue"]["views"]
    assert 0 < low < mid
    assert score(fee=low)["verdict"] == desk.BUY
    assert score(fee=low + 1)["verdict"] == desk.HAGGLE
    assert score(fee=mid + 1)["verdict"] == desk.PASS


def test_more_early_shares_predict_more_views():
    assert score(early_shares=3000)["views"] > 2 * score(early_shares=100)["views"]


def test_checks_find_every_planted_fault():
    kept, report = checks.clean(history())
    assert [r["rows"] for r in report] == [90, 90, 60, 30, 60]
    assert len({r["clip_id"] for r in kept}) == len(kept)
    assert all(r["views"] and r["seconds"] > 0 and r["category"] == r["category"].strip().lower() for r in kept)


def test_model_beats_the_category_median_on_newer_clips_and_checking_the_data_matters():
    d = client.get("/api/data").json()
    good, raw = d["checked"], d["unchecked"]
    assert good["error_pct"] < 0.7 * good["baseline_error_pct"]
    assert 74 <= good["inside_range_pct"] <= 86
    assert raw["error_pct"] > good["error_pct"] + 2
    assert raw["top_picks_hit_pct"] < good["top_picks_hit_pct"]


def test_queue_is_ordered_by_expected_profit_and_bad_input_is_refused():
    rows = client.get("/api/queue?rpm=2").json()
    profit = [r["revenue"]["views"] - r["fee"] for r in rows]
    assert profit == sorted(profit, reverse=True)
    assert {r["verdict"] for r in rows} == {desk.BUY, desk.HAGGLE, desk.PASS}
    flipped = [r for r in rows if r["unchecked"]["verdict"] != r["verdict"]]
    assert any(r["category"] == "stunts" and r["unchecked"]["views"] > 2 * r["views"] for r in flipped)
    assert client.post("/api/score", json={**CLIP, "seconds": 0}).status_code == 422
    assert client.get("/api/queue?rpm=0").status_code == 422
