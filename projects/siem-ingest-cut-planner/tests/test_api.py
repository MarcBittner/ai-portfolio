"""The sample estate and the HTTP layer, including what a second visitor or a bad file does."""

from fastapi.testclient import TestClient

from cutplanner.main import app, sample

client = TestClient(app)


def post(path="/api/review", **body):
    return client.post(path, json=body)


def test_the_cut_on_the_table_is_refused_with_the_detections_it_blinds():
    out = post().json()
    assert out["verdict"]["state"] == "blocked"
    assert "Password spray from one address" in out["result"]["lost"]
    assert len(out["result"]["lost"]) == 8 and len(out["result"]["retention_breaks"]) == 2


def test_the_planned_cut_reaches_the_budget_tier_and_loses_nothing():
    out = post("/api/plan").json()
    assert out["tier"] == 2500 and out["verdict"]["state"] == "clear"
    assert out["result"]["gb_per_day"] == 2184.9 and out["target_gb"] == 2272.7
    # 4,000 tier less 2,500 tier less 150 GB a day of archive at 0.10 for a year
    assert out["money"]["saving_usd"] == 2_140_000 - 1_480_000 - 5_475
    assert out["plan"]["lowest_tier_without_loss"] == 2500


def test_a_lower_tier_changes_the_advice_and_names_the_price():
    out = post("/api/plan", tier=2000).json()
    assert out["verdict"]["state"] == "signoff"
    assert out["result"]["lost"] == ["Bulk object download by one role"]
    text = post("/api/record", tier=2000, selected=out["result"]["selected"]).json()
    assert "Needs a named risk owner" in text["record"] and "Bulk object download" in text["record"]
    assert "Commit tier to sign: 2,000 GB/day" in text["record"]
    assert "filters:" in text["config"]


def test_each_request_carries_its_own_files_so_visitors_cannot_disturb_each_other():
    mine = dict(sample())
    mine["cuts"] = "cuts: [{id: only, source: network.dns, action: drop}]"
    assert [c["id"] for c in post(**mine).json()["cuts"]] == ["only"]
    assert len(post().json()["cuts"]) > 10


def test_bad_requests_are_explained():
    for body, needle in (({"rules": "]["}, "YAML"), ({"tier": 7}, "tier"), ({"selected": ["nope"]}, "nope"),
                         ({"growth_pct": -1}, "growth_pct"), ({"rules": "x" * 300_000}, "rules")):
        response = post(**body)
        assert response.status_code == 422 and needle in response.json()["error"]
    assert client.post("/api/review", content=b"x" * 900_000).status_code == 413
    assert client.get("/health").json() == {"status": "ok"}
    assert "Reset sample data" in client.get("/").text
