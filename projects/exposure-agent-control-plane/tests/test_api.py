import pytest
from fastapi.testclient import TestClient

from exposure_agents import agents
from exposure_agents.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_store(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    agents.reset_store()
    yield
    agents.reset_store()


def headers(tenant="aurora-industrial", role="analyst", actor="tester"):
    return {"X-Tenant-Id": tenant, "X-Role": role, "X-Actor": actor}


def test_health_and_index():
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200
    assert "Exposure agent control plane" in page.text


def test_meta_lists_domain_contract():
    meta = client.get("/api/meta").json()
    assert meta["defaults"]["tenant"] == "aurora-industrial"
    assert [t["id"] for t in meta["tenants"]] == ["aurora-industrial", "basalt-health", "cypress-logistics"]
    assert {tool["id"] for tool in meta["tools"]} == {
        "match_intel", "rank_exposures", "assemble_briefing", "publish_package",
    }
    assert "configure_agent" in meta["actions"]


def test_state_is_scoped_by_tenant_header():
    aurora = client.get("/api/state", headers=headers("aurora-industrial")).json()
    assert all(row["id"].startswith("EXP-AUR-") for row in aurora["exposures"])
    basalt = client.get("/api/state", headers=headers("basalt-health")).json()
    assert all(row["id"].startswith("EXP-BAS-") for row in basalt["exposures"])
    assert "EXP-AUR-001" not in [row["id"] for row in basalt["exposures"]]
    missing = client.get("/api/state", headers=headers("no-such-tenant"))
    assert missing.status_code == 404


def test_invalid_role_is_rejected():
    response = client.get("/api/state", headers=headers(role="superuser"))
    assert response.status_code == 400


def test_viewer_cannot_run_agent_but_analyst_can():
    denied = client.post("/api/agent/run", json={"agent_id": "triage-agent"}, headers=headers(role="viewer"))
    assert denied.status_code == 403
    ok = client.post("/api/agent/run", json={"agent_id": "triage-agent"}, headers=headers())
    assert ok.status_code == 200
    body = ok.json()
    assert body["deliverable"]["top_exposure"] == "EXP-AUR-001"
    assert body["guardrail_events"][0]["indicator_id"] == "indicator--feed-005"
    assert body["steps"][0]["name"] == "load_context"


def test_hunt_approval_flow_over_api():
    run = client.post("/api/agent/run", json={"agent_id": "hunt-agent", "exposure_id": "EXP-AUR-002"}, headers=headers())
    assert run.status_code == 200
    approval_id = run.json()["approval"]["id"]
    denied = client.post(f"/api/approvals/{approval_id}/decide", json={"decision": "approve"},
                         headers=headers(role="analyst", actor="analyst.one"))
    assert denied.status_code == 403
    approved = client.post(f"/api/approvals/{approval_id}/decide", json={"decision": "approve"},
                           headers=headers(role="responder", actor="resp.one"))
    assert approved.status_code == 200
    assert approved.json()["outbox_entry"]["kind"] == "hunt_package"
    assert approved.json()["audit_chain"]["ok"] is True
    state = client.get("/api/state", headers=headers()).json()
    assert len(state["outbox"]) == 1
    assert state["outbox"][0]["approved_by"] == "resp.one"
    assert state["runs"][0]["published"] is True


def test_cross_tenant_approval_is_not_found_over_api():
    run = client.post("/api/agent/run", json={"agent_id": "hunt-agent"}, headers=headers("basalt-health")).json()
    approval_id = run["approval"]["id"]
    wrong = client.post(f"/api/approvals/{approval_id}/decide", json={"decision": "approve"},
                        headers=headers("aurora-industrial", "responder", "resp.one"))
    assert wrong.status_code == 404


def test_configure_agent_validation_and_permission():
    state = client.get("/api/state", headers=headers()).json()
    base = next(agent for agent in state["agents"] if agent["id"] == "hunt-agent")
    insecure = dict(base, require_approval=False)
    bad = client.post("/api/agent/configure", json={"config": insecure}, headers=headers(role="tenant-admin"))
    assert bad.status_code == 422
    assert any("human approval" in e for e in bad.json()["errors"])
    good = client.post("/api/agent/configure", json={"config": dict(base, name="Hunt package agent v2")},
                       headers=headers(role="tenant-admin"))
    assert good.status_code == 200
    assert good.json()["config"]["name"] == "Hunt package agent v2"
    denied = client.post("/api/agent/configure", json={"config": base}, headers=headers(role="analyst"))
    assert denied.status_code == 403


def test_permissions_probe_over_api():
    denied = client.post("/api/permissions/probe", json={"target_tenant": "basalt-health", "action": "view_state"},
                         headers=headers())
    assert denied.status_code == 200
    assert denied.json()["allowed"] is False
    same = client.post("/api/permissions/probe", json={"target_tenant": "aurora-industrial", "action": "view_state"},
                       headers=headers())
    assert same.json()["allowed"] is True


def test_deployment_profile_endpoint():
    saas = client.get("/api/deploy/profile?mode=saas", headers=headers()).json()["profile"]
    onprem = client.get("/api/deploy/profile?mode=on-prem", headers=headers()).json()["profile"]
    assert saas["tenancy"]["shape"] == "multi-tenant"
    assert onprem["tenancy"]["shape"] == "single-tenant install"
    assert saas["image"] == onprem["image"]
    bad = client.get("/api/deploy/profile?mode=cloud", headers=headers())
    assert bad.status_code == 400


def test_eval_endpoint_passes():
    response = client.get("/api/eval", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["gate"] == "pass"
    assert body["failed"] == 0
    assert body["total"] == 8
    denied = client.get("/api/eval", headers=headers(role="viewer"))
    assert denied.status_code == 403


def test_unknown_agent_and_bad_decision():
    missing = client.post("/api/agent/run", json={"agent_id": "does-not-exist"}, headers=headers())
    assert missing.status_code == 404
    run = client.post("/api/agent/run", json={"agent_id": "hunt-agent"}, headers=headers()).json()
    bad = client.post(f"/api/approvals/{run['approval']['id']}/decide", json={"decision": "maybe"},
                      headers=headers(role="responder"))
    assert bad.status_code == 400
