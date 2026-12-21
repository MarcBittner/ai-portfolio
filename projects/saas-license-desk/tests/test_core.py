from fastapi.testclient import TestClient

from saas_desk import core
from saas_desk.api import app

c = TestClient(app)


def setup_function() -> None:
    core.STATE.reset()


def test_health():
    assert c.get("/health").status_code == 200


def test_leavers_found_with_critical_admin():
    f = c.get("/api/reconcile").json()["findings"]
    leaver = [x for x in f if x["kind"] == "leaver-access"]
    assert {x["employee"] for x in leaver} >= {"Eli Stone", "Ivo Novak", "Omar Reed"}
    assert any(x["severity"] == "critical" and x["app"] == "Salesforce" for x in leaver)


def test_leave_is_not_a_finding():
    f = c.get("/api/reconcile").json()["findings"]
    assert not any(x["employee"] == "Kai Dunn" and x["kind"] in ("dormant", "leaver-access") for x in f)


def test_over_purchased_detected():
    f = c.get("/api/reconcile").json()["findings"]
    assert any(x["kind"] == "over-purchased-seats" and x["app"] == "Zoom" for x in f)


def test_reclaim_removes_seat_and_counts_saving():
    fid = next(x["id"] for x in c.get("/api/reconcile").json()["findings"]
               if x["kind"] == "leaver-access" and x["app"] == "Salesforce")
    before = c.get("/api/summary").json()
    r = c.post("/api/reclaim", json={"finding_id": fid})
    assert r.status_code == 200
    after = c.get("/api/summary").json()
    assert after["seats"] == before["seats"] - 1 and after["reclaimed_saving"] == 165.0


def test_reclaim_refuses_non_seat_finding():
    fid = next(x["id"] for x in c.get("/api/reconcile").json()["findings"] if x["kind"] == "unowned-app")
    assert c.post("/api/reclaim", json={"finding_id": fid}).status_code == 409


def test_forecast_tier_and_overage():
    r = c.get("/api/forecast?new_hires=40").json()
    slack = next(a for a in r["apps"] if a["app"] == "Slack")
    assert slack["over_purchased"] and slack["note"]


def test_triage_and_unmatched_is_labelled():
    t = c.post("/api/triage", json={"text": "My laptop was stolen at the airport"}).json()
    assert t["category"] == "lost-device" and t["priority"] == "P1"
    u = c.post("/api/triage", json={"text": "the printer smells funny"}).json()
    assert not u["matched"] and u["note"]


def test_hire_unknown_role_404():
    assert c.get("/api/hire?role=Astronaut").status_code == 404


def test_sop_markdown():
    assert "Offboarding" in c.get("/api/sop/offboarding").json()["markdown"]
