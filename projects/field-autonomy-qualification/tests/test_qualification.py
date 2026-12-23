from fastapi.testclient import TestClient

from fieldqual.api import app
from fieldqual.model import Design, stop_distance
from fieldqual.release import evaluate, trade_study

client = TestClient(app)


def rows(design):
    return {r["key"]: r for r in evaluate(design)["conditions"]}


def test_stop_distance_grows_with_speed_and_frames():
    assert stop_distance(10, 3) > stop_distance(8, 3)
    assert stop_distance(8, 6) > stop_distance(8, 3)


def test_starting_design_is_released_in_clear_daylight_only():
    result = evaluate(Design())
    assert result["decision"] == "Release with operating limits"
    assert result["released"] == ["Clear daylight"]


def test_short_range_means_do_not_run():
    assert rows(Design("camera"))["dust"]["verdict"] == "Do not run"


def test_thin_field_evidence_blocks_release_even_with_margin():
    night = rows(Design("camera_radar_thermal", 8, 6))["night"]
    assert night["verdict"] == "Supervised only"
    assert night["reasons"] == ["only 18 field hours, needs 40"]


def test_trade_study_keeps_productivity_and_the_dearest_set_passes_every_issue():
    study = {o["sensors"]: o for o in trade_study()}
    assert all(o["acres_per_hour"] >= 30 for o in study.values())
    assert study["camera_radar_thermal"]["issues_passed"] == 3
    assert study["camera_radar"]["issues_passed"] < 3


def test_api_and_plan():
    assert client.get("/health").json() == {"ok": True}
    assert "qualification" in client.get("/").text
    body = client.post("/api/evaluate", json={"accepted": ["FI-34"]}).json()
    issue = next(i for i in body["issues"] if i["id"] == "FI-34")
    assert issue["accepted"] and issue["result"] == "Fail"
    plan = client.get("/api/plan.md", params={"accepted": "FI-34"}).text
    assert "| FI-34 |" in plan and "| FI-31 |" not in plan
    assert client.post("/api/evaluate", json={"speed_mph": 40}).status_code == 422
