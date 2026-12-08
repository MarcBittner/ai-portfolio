from fastapi.testclient import TestClient

from permrel.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "permission-service-reliability" in c.get("/").text


def test_six_incidents_listed():
    assert {i["key"] for i in c.get("/api/incidents").json()} == {
        "bad_deploy", "saturation", "dependency_failure", "noisy_alert", "config_drift", "false_alarm"}


def test_investigate_links_every_conclusion_to_resolvable_evidence():
    r = post("/api/investigate", incident="bad_deploy").json()
    assert r["root_cause"] == "bad_deploy" and r["summary"]["source"]
    for eid in r["cites"]:
        e = c.get(f"/api/incidents/bad_deploy/evidence/{eid}")
        assert e.status_code == 200 and e.json()["query"]
    assert c.get("/api/incidents/bad_deploy/evidence/E999").status_code == 404


def test_execute_without_approval_is_refused_and_audited():
    r = post("/api/actions/execute", incident="bad_deploy", action="rollback_deploy", session="t-noappr")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noappr").json()["audit"][0]["action"] == "refused"


def test_propose_approve_execute_flow():
    s = "t-flow"
    p = post("/api/actions/propose", incident="bad_deploy", action="rollback_deploy", session=s).json()
    assert not p["blocked"] and p["checks"]
    assert post("/api/actions/approve", incident="bad_deploy", action="rollback_deploy", session=s).status_code == 200
    r = post("/api/actions/execute", incident="bad_deploy", action="rollback_deploy", session=s).json()
    assert r["effect"] == "recovered"
    assert [a["action"] for a in r["audit"]] == ["proposed", "approved", "executed (simulated)"]
    assert post("/api/actions/execute", incident="bad_deploy", action="rollback_deploy", session=s).status_code == 409


def test_blocked_action_cannot_be_approved():
    r = post("/api/actions/approve", incident="dependency_failure", action="scale_capacity", session="t-blk")
    assert r.status_code == 422 and "baseline" in r.json()["detail"]


def test_unknown_inputs():
    assert post("/api/investigate", incident="nope").status_code == 404
    assert post("/api/actions/propose", incident="bad_deploy", action="rm_rf", session="x").status_code == 404


def test_rules_endpoint():
    assert "CheckErrorBudgetFastBurn" in c.get("/api/slo/rules").text
