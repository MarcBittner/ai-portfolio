from fastapi.testclient import TestClient

from loanops import features, plan, serving
from loanops.app import app

client = TestClient(app)


def test_lag_hides_recent_events():
    person = {"decide_at": 30.0, "repaid_on_time_90d": 2, "days_on_book": 9, "amount": 50}
    ev = [("a", "failed_debit", 20.0, 0.0), ("a", "topup", -100.0, 5.0)]
    assert features.row(person, ev)[2] == 1
    assert features.row(person, ev, lag_min=25)[2] == 0


def test_stream_lag_breaks_objectives_and_guard_stops_wrong_decisions():
    lagged = serving.replay("stream_lag")
    assert {"stale_pct", "wrong_pct"} <= set(lagged["breached"])
    assert lagged["bad_approvals"] > 0
    guarded = serving.replay("stream_lag", stale_guard=True)
    assert guarded["wrong"] == 0 and guarded["held"] == serving.APPLICATIONS


def test_normal_hour_is_within_objectives():
    assert serving.replay("normal")["breached"] == []


def test_capacity_and_rollback_fix_latency():
    assert "p99_ms" in serving.replay("partner_launch")["breached"]
    assert "p99_ms" not in serving.replay("partner_launch", replicas=6)["breached"]
    assert "p99_ms" in serving.replay("big_model")["breached"]
    assert "p99_ms" not in serving.replay("big_model", champion_only=True)["breached"]


def test_release_gate_depends_on_traffic_share():
    low = client.get("/api/release?traffic_pct=10").json()
    full = client.get("/api/release?traffic_pct=100").json()
    assert low["checks"][3]["pass"] and not full["checks"][3]["pass"]
    assert not full["promote"]


def test_incident_follow_up_pushes_work_out_of_the_quarter():
    before, after = plan.quarter(), plan.quarter(["stream_lag", "partner_launch"])
    assert after["committed"] <= after["capacity"]
    deferred = {i["id"] for i in after["items"] if not i["committed"]}
    assert deferred - {i["id"] for i in before["items"] if not i["committed"]}


def test_routes():
    assert client.get("/health").json() == {"ok": True}
    assert "Loan scoring" in client.get("/").text
    assert client.get("/api/replay?incident=nope").status_code == 422
