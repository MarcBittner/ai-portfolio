import pytest
from fastapi.testclient import TestClient

from radardesk import analysis
from radardesk.api import app
from radardesk.radar import PD_REQUIRED, RADARS, pd, range_at_pd

client = TestClient(app)


def test_range_equation_round_trips_and_follows_fourth_root():
    radar = RADARS["x"]
    reach = range_at_pd(radar, 0.01)
    assert pd(radar, reach, 0.01) == pytest.approx(PD_REQUIRED)
    assert range_at_pd(radar, 0.16) == pytest.approx(2 * reach)


def test_default_trade_study_picks_the_only_full_pass():
    plan = client.post("/api/plan", json={}).json()
    assert [c["passed"] for c in plan["candidates"]].count(5) == 1
    assert plan["candidates"][0]["key"] == "x"
    assert len(plan["requirements"]) == 5


def test_longer_warning_leaves_no_candidate():
    plan = client.post("/api/plan", json={"warning_s": 180}).json()
    assert plan["verdict"].startswith("No candidate")


def test_flights_fail_treeline_and_crossing_but_not_open_field():
    body = client.post("/api/test", json={}).json()
    results = {v["condition"]: v["result"] for v in body["verdicts"]}
    assert results == {"open": "Verified", "treeline": "Failed", "crossing": "Failed"}
    treeline = next(c for c in body["conditions"] if c["key"] == "treeline")
    assert treeline["measured_loss_db"] - treeline["planned_loss_db"] >= 3
    assert any(f["owner"] == "Signal processing" for f in body["findings"])
    assert "REQ-2 only asks" in body["findings"][-1]["detail"]
    assert "verify 'REQ-1'" in body["sysml"]


def test_fit_recovers_a_known_loss():
    radar = RADARS["x"]
    rows = [{"range_m": r, "looks": 10_000, "hits": round(10_000 * pd(radar, r, 0.01, 7.0))}
            for r in (1500, 2500, 3500)]
    assert analysis.fit_loss_db(radar, rows, 0.01) == pytest.approx(7.0, abs=0.1)


def test_few_looks_are_not_called_a_pass():
    log = "condition,range_m,looks,hits\nopen,3000,5,5"
    body = client.post("/api/test", json={"log": log}).json()
    assert body["verdicts"][0]["result"] == "Not enough data"


def test_short_flights_are_not_extrapolated():
    log = "condition,range_m,looks,hits\nopen,1000,100,100"
    body = client.post("/api/test", json={"log": log}).json()
    assert body["verdicts"][0]["result"] == "Not enough data"


@pytest.mark.parametrize("log", ["nope", "condition,range_m,looks,hits\nopen,3000,5,9",
                                 "condition,range_m,looks,hits\nmoon,3000,5,1",
                                 "condition,range_m,looks,hits\nopen,3000", "condition,range_m,looks,hits"])
def test_bad_logs_are_refused(log):
    assert client.post("/api/test", json={"log": log}).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Counter-drone radar" in client.get("/").text
