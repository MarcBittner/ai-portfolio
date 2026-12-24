import pytest
from fastapi.testclient import TestClient

from emrwave.api import app, desk
from emrwave.engine import auth_problem

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()


def act(clinic, action, target="", reason=""):
    return client.post(f"/api/clinics/{clinic}/{action}", json={"target": target, "reason": reason})


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "EMR go-live readiness" in client.get("/").text


def test_opening_picture():
    totals = client.get("/api/summary").json()["totals"]
    assert totals == {"clinics": 6, "ready": 1, "live": 0, "at_risk": 7}


def test_each_authorization_fault_is_found():
    found = {auth_problem(p)[0] for p in desk.data["procedures"].values() if auth_problem(p)}
    assert found == {"missing", "wrong_code", "expires", "not_carried"}


def test_go_live_is_refused_until_the_authorization_is_copied():
    refused = client.post("/api/clinics/birch-hollow/go-live")
    assert refused.status_code == 409
    assert "without a usable authorization" in refused.json()["detail"]
    assert act("birch-hollow", "copy-auth", "birch-hollow-1").status_code == 200
    live = client.post("/api/clinics/birch-hollow/go-live").json()
    assert live["live"] and len(live["retire"]) == 3
    assert act("birch-hollow", "copy-auth", "birch-hollow-1").status_code == 409


def test_copy_cannot_fix_an_expired_authorization():
    assert act("alder-creek", "copy-auth", "alder-creek-2").status_code == 409
    assert act("alder-creek", "record-approval", "alder-creek-2", "").status_code == 422
    assert act("alder-creek", "record-approval", "alder-creek-2", "APR-7781").status_code == 200


def test_reschedule_leaves_the_fault_visible_but_not_blocking():
    body = act("alder-creek", "reschedule", "alder-creek-5").json()
    row = next(p for p in body["procedures"] if p["id"] == "alder-creek-5")
    assert row["problem"] == "missing" and row["moved"] and not row["blocks"]


def test_workflow_governance():
    assert act("alder-creek", "approve-exception", "auth", "short").status_code == 422
    assert act("alder-creek", "approve-exception", "auth", "No central cover on Fridays yet").status_code == 200
    assert act("dover-mills", "approve-exception", "ultrasound", "Sonographer prefers free text").status_code == 409
    assert act("dover-mills", "retest", "ultrasound").status_code == 409
    act("dover-mills", "adopt-standard", "ultrasound")
    assert act("dover-mills", "retest", "ultrasound").status_code == 200


def test_every_clinic_can_be_cleared_from_the_screen_actions():
    for clinic in list(desk.data["clinics"]):
        body = client.get(f"/api/clinics/{clinic}").json()
        for p in body["procedures"]:
            if p["problem"] == "not_carried":
                act(clinic, "copy-auth", p["id"])
            elif p["problem"]:
                act(clinic, "record-approval", p["id"], "APR-0001")
        for r in body["records"]:
            act(clinic, "reload", r["kind"])
        for w in body["workflows"]:
            if w["differs"]:
                act(clinic, "adopt-standard", w["step"])
        for t in body["tests"]:
            act(clinic, "retest", t["id"])
        for name in body["untrained"]:
            act(clinic, "train", name)
        assert client.post(f"/api/clinics/{clinic}/go-live").status_code == 200
    assert client.get("/api/summary").json()["totals"]["live"] == 6


def test_unknown_targets():
    assert client.get("/api/clinics/nope").status_code == 404
    assert act("cedar-point", "nope").status_code == 404
