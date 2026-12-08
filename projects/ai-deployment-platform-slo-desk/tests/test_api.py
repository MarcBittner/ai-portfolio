import pytest
from fastapi.testclient import TestClient

from slodesk.api import app

c = TestClient(app)
H = {"x-session": "api-test"}


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "ai-deployment-platform-slo-desk" in c.get("/").text


def test_catalog_has_six_incidents_three_guided():
    cat = c.get("/api/incidents").json()
    assert len(cat) == 6 and sum(x["guided"] for x in cat) == 3


def test_investigate_then_approval_flow():
    r = c.post("/api/investigate", json={"incident": "bad-deploy"}).json()
    assert r["conclusion"]["cause"] == "bad_deploy" and r["summary"]["source"].startswith("offline")
    aid = "bad-deploy:rollback"
    assert c.post("/api/actions/propose", json={"incident": "bad-deploy", "action": aid}, headers=H).json()["status"] == "proposed"
    assert c.post("/api/actions/execute", json={"action": aid, "approve": False}, headers=H).status_code == 409
    assert c.post("/api/actions/decide", json={"action": aid, "approve": True}, headers=H).json()["status"] == "executed (simulated)"
    st = c.get("/api/actions/state", headers=H).json()
    assert st["chain_ok"] and len(st["audit"]) == 4
    pm = c.post("/api/postmortem", json={"incident": "bad-deploy"}, headers=H).json()
    assert any("rollback" in a.lower() or "Roll back" in a for a in pm["actions_taken"])


def test_read_only_and_unknown_actions_are_rejected():
    assert c.post("/api/actions/propose", json={"incident": "bad-deploy", "action": "bad-deploy:check_canary"}, headers=H).status_code == 400
    assert c.post("/api/actions/decide", json={"action": "nope", "approve": True}, headers=H).status_code == 404


@pytest.mark.parametrize("eid,code", [("ev:1", 200), ("ev:99", 404), ("ts:inference-gw.p99_ms:0-10", 200), ("zz:1", 404)])
def test_evidence_links(eid, code):
    assert c.get("/api/evidence", params={"incident": "bad-deploy", "id": eid}).status_code == code


def test_unknown_incident_and_seed_bounds():
    assert c.get("/api/incidents/nope").status_code == 404
    assert c.get("/api/incidents/bad-deploy?seed=500").status_code == 404


def test_slo_oncall_eval_ask():
    assert c.get("/api/slo").json()["tiers"][0]["budget_minutes_30d"] == 21.6
    assert "ErrorBudgetFastBurn" in c.get("/api/slo/rules?service=deploy-api").json()["rules"]
    assert c.get("/api/slo/rules?service=x").status_code == 404
    assert c.get("/api/oncall").json()["synthetic"] is True
    assert c.get("/api/eval").json()["pass"] is True
    a = c.post("/api/ask", json={"question": "fail over to the secondary RPC provider"}).json()
    assert a["sections"][0]["id"] == "RB-DEP/1" and a["source"].startswith("offline")
