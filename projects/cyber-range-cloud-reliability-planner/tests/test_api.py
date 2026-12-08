from fastapi.testclient import TestClient

from rangerel.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "cyber-range-cloud-reliability-planner" in c.get("/").text


def test_six_incidents_listed():
    assert {i["key"] for i in c.get("/api/incidents").json()} == {
        "bad_image", "quota_exhausted", "provider_outage", "noisy_alert", "config_drift", "false_alarm"}


def test_investigate_links_every_conclusion_to_resolvable_evidence():
    r = post("/api/investigate", incident="bad_image").json()
    assert r["root_cause"] == "bad_image" and r["summary"]["source"]
    for eid in r["cites"]:
        e = c.get(f"/api/incidents/bad_image/evidence/{eid}")
        assert e.status_code == 200 and e.json()["query"]
    assert c.get("/api/incidents/bad_image/evidence/E999").status_code == 404


def test_execute_without_approval_is_refused_and_audited():
    r = post("/api/actions/execute", incident="bad_image", action="rollback_image", session="t-noappr")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noappr").json()["audit"][0]["action"] == "refused"


def test_propose_approve_execute_flow():
    s = "t-flow"
    p = post("/api/actions/propose", incident="bad_image", action="rollback_image", session=s).json()
    assert not p["blocked"] and p["checks"]
    assert post("/api/actions/approve", incident="bad_image", action="rollback_image", session=s).status_code == 200
    r = post("/api/actions/execute", incident="bad_image", action="rollback_image", session=s).json()
    assert r["effect"] == "recovered"
    assert [a["action"] for a in r["audit"]] == ["proposed", "approved", "executed (simulated)"]
    assert post("/api/actions/execute", incident="bad_image", action="rollback_image", session=s).status_code == 409


def test_blocked_action_cannot_be_approved():
    r = post("/api/actions/approve", incident="provider_outage", action="raise_quota", session="t-blk")
    assert r.status_code == 422 and "baseline" in r.json()["detail"]


def test_unknown_inputs():
    assert post("/api/investigate", incident="nope").status_code == 404
    assert post("/api/actions/propose", incident="bad_image", action="rm_rf", session="x").status_code == 404


def test_rules_endpoint():
    assert "RangeBuildFastBurn" in c.get("/api/slo/rules").text


def test_readiness_endpoint_flips_with_waves_and_zone_loss():
    assert c.get("/api/readiness").json()["ready"] is False
    assert c.get("/api/readiness?waves=true").json()["ready"] is True
    z = c.get("/api/readiness?waves=true&down_cloud=aws-us-east&down_zones=2").json()
    assert z["ready"] is False and z["clouds"][0]["zones_up"] == 1
    assert c.get("/api/readiness?down_cloud=nope").status_code == 404
