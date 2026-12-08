from fastapi.testclient import TestClient

from failmode.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "auth-platform-failure-mode-explorer" in c.get("/").text


def test_topology_and_failures():
    t = c.get("/api/topology").json()
    assert "idp" in t["nodes"] and len(t["tenants"]) == 6
    assert {f["key"] for f in c.get("/api/failures").json()} == {
        "idp_outage", "key_rotation", "rate_limit_storm", "session_store_loss", "db_failover"}


def test_explore_reports_blast_and_applied_mitigation():
    r = post("/api/explore", failure="key_rotation", applied=["stage_key_rotation"]).json()
    assert r["before"]["failed_pct"] > 0 and r["now"]["failed_pct"] == 0
    assert r["note"]["source"]
    assert post("/api/explore", failure="nope").status_code == 404


def test_diagnose_evidence_links_resolve():
    r = post("/api/diagnose", incident="rate_limit_storm").json()
    assert r["root_cause"] == "rate_limit_storm"
    for eid in r["cites"]:
        e = c.get(f"/api/incidents/rate_limit_storm/evidence/{eid}")
        assert e.status_code == 200 and e.json()["query"]
    assert c.get("/api/incidents/rate_limit_storm/evidence/E999").status_code == 404


def test_mutating_action_needs_approval_and_is_audited():
    body = {"failure": "idp_outage", "action": "extend_idp_grace", "session": "t-a"}
    assert c.post("/api/actions/execute", json=body).status_code == 409
    assert c.post("/api/actions/propose", json=body).json()["blocked"] is False
    assert c.post("/api/actions/approve", json=body).status_code == 200
    r = c.post("/api/actions/execute", json=body).json()
    assert r["after"]["budget_burn_pct"] < r["before"]["budget_burn_pct"]
    assert c.post("/api/actions/execute", json=body).status_code == 409
    kinds = [a["action"] for a in c.get("/api/audit", params={"session": "t-a"}).json()["audit"]]
    assert kinds == ["refused", "proposed", "approved", "executed (simulated)", "refused"]


def test_wrong_action_is_blocked():
    body = {"failure": "idp_outage", "action": "db_proxy", "session": "t-b"}
    assert c.post("/api/actions/propose", json=body).json()["blocked"] is True
    assert c.post("/api/actions/approve", json=body).status_code == 422


def test_approvals_are_per_session():
    body = {"failure": "db_failover", "action": "db_proxy", "session": "t-c"}
    c.post("/api/actions/approve", json=body)
    assert c.post("/api/actions/execute", json={**body, "session": "t-d"}).status_code == 409


def test_policy_endpoint():
    r = post("/api/policy/check", agent="billing-agent", action="invoices:write", tenant="t3").json()
    assert r["decision"] == "deny" and r["rule"] == "P4"
    assert len(c.get("/api/policy").json()["samples"]) == 8


def test_eval_passes_offline():
    r = c.get("/api/eval").json()
    assert r["pass"] is True and r["evidence_links_broken"] == 0
    assert r["per_class"]["false_alarm"]["accuracy"] == 1.0
