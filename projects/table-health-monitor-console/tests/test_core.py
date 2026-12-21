import pytest
from fastapi.testclient import TestClient

from table_health import api, data, detect


@pytest.fixture(autouse=True)
def clean():
    api.FEEDBACK.clear()
    api.SENSITIVITY.clear()


client = TestClient(api.app)


def test_planted_incident_is_found_and_normal_days_are_quiet():
    r = client.get("/api/monitors/orders/row_count").json()
    days = [a["day"] for a in r["anomalies"]]
    assert 41 in days
    assert len(days) <= 2


def test_weekend_dip_is_not_an_anomaly():
    r = client.get("/api/monitors/payments/row_count").json()
    assert r["anomalies"] == []


def test_sensitivity_changes_what_is_flagged():
    quiet = client.get("/api/monitors/shipments/late_rate?sensitivity=0").json()["anomalies"]
    loud = client.get("/api/monitors/shipments/late_rate?sensitivity=1").json()["anomalies"]
    assert len(loud) > len(quiet)
    assert 40 in [a["day"] for a in quiet]


def test_flat_series_does_not_divide_by_zero():
    b = detect.band([5.0] * 21, 0, 0.5)
    assert all(abs(z) < 1e-9 for z in b["z"])
    assert detect.anomalies([5.0] * 21, 0, 1.0) == []


def test_root_cause_names_the_planted_segment():
    r = client.get("/api/anomalies/orders.row_count@41/root-cause").json()
    assert r["segments"][0]["segment"] == "EU"
    assert r["segments"][0]["share"] > 0.7
    assert "EU" in r["summary"]
    assert abs(sum(s["share"] for s in r["segments"]) - 1) < 1e-9


def test_monitor_status_flips_when_alert_is_reviewed():
    before = {m["table"] + m["metric"]: m for m in client.get("/api/monitors").json()["monitors"]}
    assert before["signupsrow_count"]["status"] == "alert"
    client.post("/api/anomalies/signups.row_count@43/feedback", json={"verdict": "expected"})
    after = {m["table"] + m["metric"]: m for m in client.get("/api/monitors").json()["monitors"]}
    assert after["signupsrow_count"]["status"] == "healthy"


def test_feedback_hint_after_repeated_expected():
    client.post("/api/anomalies/signups.row_count@43/feedback", json={"verdict": "expected"})
    r = client.post("/api/anomalies/orders.row_count@41/feedback", json={"verdict": "expected"})
    assert r.json()["summary"]["hint"]


def test_rejects_bad_input():
    assert client.get("/api/monitors/nope/x").status_code == 404
    assert client.get("/api/monitors/orders/row_count?sensitivity=2").status_code == 422
    assert client.put("/api/monitors/orders/row_count", json={"sensitivity": -1}).status_code == 422
    assert client.put("/api/monitors/nope/x", json={"sensitivity": 0.5}).status_code == 404
    r = client.post("/api/anomalies/nope@1/feedback", json={"verdict": "issue"})
    assert r.status_code == 404
    assert client.post(
        "/api/anomalies/orders.row_count@41/feedback", json={"verdict": "maybe"}
    ).status_code == 422
    assert client.get("/api/anomalies/garbage/root-cause").status_code == 404


def test_saved_sensitivity_is_used():
    client.put("/api/monitors/shipments/late_rate", json={"sensitivity": 1})
    r = client.get("/api/monitors/shipments/late_rate").json()
    assert r["saved_sensitivity"] == 1
    assert len(r["anomalies"]) > 1


def test_series_matches_sql_aggregate():
    db = data.build()
    total = db.execute(
        "SELECT SUM(value) FROM daily WHERE tbl='orders' AND name='row_count' AND day=0"
    ).fetchone()[0]
    assert data.series(db, "orders", "row_count")[0] == pytest.approx(total)
