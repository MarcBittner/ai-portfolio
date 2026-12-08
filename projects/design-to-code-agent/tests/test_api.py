import pytest
from fastapi.testclient import TestClient

from design_to_code_agent.api import app
from design_to_code_agent.sample import SAMPLE_SOURCE

H = {"x-session": "t1"}


@pytest.fixture()
def c():
    client = TestClient(app)
    client.post("/api/reset", json={}, headers=H)
    return client


def propose(c, prompt, role="designer", h=H):
    r = c.post("/api/propose", json={"prompt": prompt, "role": role}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page(c):
    assert c.get("/health").json()["status"] == "ok"
    page = c.get("/")
    assert page.status_code == 200 and "Design-to-code agent" in page.text
    ws = c.get("/api/workspace", headers=H).json()
    assert ws["source"] == SAMPLE_SOURCE and len(ws["guided"]) == 3 and 'data-node="cta"' in ws["html"]


def test_accept_changes_source_and_undo_restores_it(c):
    p = propose(c, "Make the main call to action larger and say 'Start free trial'")
    assert p["planner"]["kind"] == "rules" and [i["status"] for i in p["items"]] == ["ok", "ok"]
    assert any(line.startswith("+") and "Start free trial" in line for line in p["diff"])
    out = c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [0, 1]}, headers=H).json()
    assert out["applied"] == [0, 1] and 'size="lg"' in out["source"] and "Start free trial" in out["source"]
    undone = c.post("/api/undo", json={}, headers=H).json()
    assert undone["undone"] and undone["source"] == SAMPLE_SOURCE


def test_partial_accept_applies_only_ticked_changes(c):
    p = propose(c, "Make the main call to action larger and say 'Start free trial'")
    out = c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [1]}, headers=H).json()
    assert out["applied"] == [1] and 'size="md">Start free trial' in out["source"]


def test_reject_all_changes_nothing_and_is_audited(c):
    p = propose(c, "Add a 'Most popular' badge to the Pro card")
    out = c.post(f"/api/proposals/{p['id']}/decide", json={"accept": []}, headers=H).json()
    assert out["source"] == SAMPLE_SOURCE and out["audit"][-1]["kind"] == "reject"


def test_rejecting_an_insert_skips_dependent_changes(c):
    p = propose(c, "Add a 'New' badge to the Pro card")
    pre = c.post(f"/api/proposals/{p['id']}/preview", json={"accept": []}, headers=H).json()
    assert pre["diff"] == []


def test_proposal_can_only_be_decided_once(c):
    p = propose(c, "Make the Pro button larger")
    assert c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers=H).status_code == 200
    assert c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers=H).status_code == 409


def test_designer_is_blocked_at_the_boundary_and_engineer_is_not(c):
    p = propose(c, "Change the checkout button to red")
    assert p["items"][0]["status"] == "blocked" and p["accept"] == []
    p2 = propose(c, "Make the pay button secondary")
    assert p2["items"][0]["code"] == "locked"
    out = c.post(f"/api/proposals/{p2['id']}/decide", json={"accept": [0]}, headers=H).json()
    assert out["applied"] == [] and out["source"] == SAMPLE_SOURCE
    p3 = propose(c, "Make the pay button secondary", role="engineer")
    out = c.post(f"/api/proposals/{p3['id']}/decide", json={"accept": [0]}, headers=H).json()
    assert out["applied"] == [0] and 'variant="secondary" size="lg"' in out["source"]


def test_role_cannot_be_escalated_at_decide_time(c):
    p = propose(c, "Make the pay button secondary", role="designer")
    out = c.post(
        f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers={**H, "x-role": "engineer"}
    ).json()
    assert out["applied"] == []


def test_every_decision_is_audited_in_an_intact_chain(c):
    h = {"x-session": "audit-chain"}
    p = propose(c, "Make the Pro button larger", h=h)
    c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers=h)
    state = c.post("/api/undo", json={}, headers=h).json()
    kinds = [e["kind"] for e in state["audit"]]
    assert kinds == ["propose", "accept", "undo"] and state["chain_ok"]
    assert state["audit"][0]["prompt"] == "Make the Pro button larger"


def test_workspaces_are_isolated_per_session(c):
    p = propose(c, "Make the Pro button larger")
    c.post(f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers=H)
    other = c.get("/api/workspace", headers={"x-session": "someone-else"}).json()
    assert other["source"] == SAMPLE_SOURCE
    assert (
        c.post(
            f"/api/proposals/{p['id']}/decide", json={"accept": [0]}, headers={"x-session": "x2"}
        ).status_code
        == 404
    )


def test_preview_html_is_escaped_and_sandbox_safe(c):
    html = c.get("/api/workspace", headers=H).json()["html"]
    assert "<script" not in html.lower()


def test_eval_endpoint(c):
    rep = c.get("/api/eval").json()
    assert rep["gate"]["passed"] and rep["total"]["n"] >= 20


def test_bad_inputs(c):
    assert c.post("/api/propose", json={"prompt": "x"}, headers=H).status_code == 422
    assert (
        c.post("/api/propose", json={"prompt": "Make it pop", "role": "root"}, headers=H).status_code == 422
    )
    p = propose(c, "Make it pop")
    assert p["items"] == [] and p["notes"]
