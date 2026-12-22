from fastapi.testclient import TestClient

from reqtrace.analysis import impact, lint, matrix, trade_study
from reqtrace.api import app
from reqtrace.receiver import Config, Receiver

client = TestClient(app)


def test_baseline_tests_pass_and_gaps_are_reported():
    m = matrix()
    states = {r["id"]: r["status"] for r in m["rows"]}
    assert [s for s in states.values()].count("verified") == 7
    assert states["SYS-008"] == states["SYS-009"] == "no test"
    assert "Feature 'remote control' has no unhappy requirement." in m["gaps"]
    findings = {r["id"]: r["findings"] for r in m["rows"]}
    assert findings["SYS-008"] == [] and len(findings["SYS-009"]) == 3


def test_slow_heartbeat_breaks_the_link_loss_requirement():
    r = impact({"heartbeat_ms": 250})
    assert r["broken"] == ["TC-02"]
    assert "SYS-002" in [q["id"] for q in r["requirements"]]
    assert r["worst_stop_ms"] == {"before": 430, "after": 1030}


def test_dropping_safety_and_security_checks_is_caught():
    assert impact({"reset_needs_release": False})["broken"] == ["TC-04"]
    assert impact({"verify_mac": False})["broken"] == ["TC-05"]
    assert impact({"low_battery_pct": 10})["broken"] == ["TC-07"]


def test_link_loss_stops_exactly_at_timeout():
    rx = Receiver(Config())
    rx.send("reset")
    rx.tick(399)
    assert not rx.stopped
    rx.tick(1)
    assert rx.stopped and rx.reason == "link_lost"


def test_trade_study_recommendation_is_within_budget():
    r = trade_study(5, 500)
    assert r["recommended"]["worst_stop_ms"] <= 500
    assert trade_study(5, 60)["recommended"] is None


def test_lint_flags_vague_and_passes_measurable():
    assert lint("The machine should stop fast when the signal is bad.")
    assert lint("The receiver shall stop the machine within 500 ms of the last valid frame.") == []


def test_api_surface():
    assert client.get("/health").json() == {"ok": True}
    assert "requirement" in client.get("/").text
    assert client.get("/api/matrix.csv").text.startswith("id,feature,path")
    assert client.post("/api/impact", json={"heartbeat_ms": 1}).status_code == 422
