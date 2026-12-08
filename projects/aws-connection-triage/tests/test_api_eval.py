import pytest
from fastapi.testclient import TestClient

from awstriage import evaluate
from awstriage.api import app

c = TestClient(app)
S = {"x-session": "t1"}


@pytest.fixture(autouse=True)
def nogw(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "AWS connection triage" in c.get("/").text


def test_incident_list_and_unknown():
    assert len(c.get("/api/incidents").json()) == 7
    assert c.post("/api/incidents/bogus-0/investigate").status_code == 404
    assert c.post("/api/incidents/vpn_mtu-x/investigate").status_code == 404


def test_mutating_action_flow_over_http_is_gated_and_audited():
    a = c.post("/api/incidents/sg_ingress-0/investigate", headers=S).json()
    first = a["actions"][0]["id"]
    assert c.post(f"/api/actions/{first}/apply", headers=S).status_code == 409
    assert c.post(f"/api/actions/{first}/approve", json={"approver": "sam"}, headers=S).json()["state"] == "approved"
    assert c.post(f"/api/actions/{first}/apply", headers=S).json()["state"] == "applied (simulated)"
    assert [e["event"] for e in c.get("/api/audit", headers=S).json() if e["action"] == first] == ["proposed", "approved", "applied"]


def test_blocked_action_refused_over_http():
    a = c.post("/api/incidents/sg_ingress-0/investigate", headers=S).json()
    blocked = next(x for x in a["actions"] if x["blocked"])
    r = c.post(f"/api/actions/{blocked['id']}/approve", json={"approver": "sam"}, headers=S)
    assert r.status_code == 409 and "0.0.0.0/0" in r.json()["detail"]


def test_sessions_are_isolated():
    a = c.post("/api/incidents/dns_stale-0/investigate", headers={"x-session": "a"}).json()["actions"][0]["id"]
    c.post(f"/api/actions/{a}/approve", json={"approver": "x"}, headers={"x-session": "a"})
    b = c.post("/api/incidents/dns_stale-0/investigate", headers={"x-session": "b"}).json()
    assert b["actions"][0]["state"] == "proposed"


def test_false_alarm_has_no_action_and_partner_note_only_for_partner():
    h = c.post("/api/incidents/healthy-0/investigate", headers=S).json()
    assert h["actions"] == [] and h["verdict"]["fault_found"] is False
    assert c.post("/api/incidents/vpn_mtu-0/investigate", headers=S).json()["partner_note"]
    assert c.post("/api/incidents/waf_partner-0/investigate", headers=S).json()["partner_note"] is None


def test_every_evidence_link_resolves_over_http():
    for kind in ("sg_ingress", "nacl_ephemeral", "tls_expired", "vpn_mtu", "dns_stale", "waf_partner"):
        iid = f"{kind}-1"
        a = c.post(f"/api/incidents/{iid}/investigate", headers=S).json()
        ev = c.get(f"/api/incidents/{iid}/evidence").json()["evidence"]
        for step in a["steps"]:
            for r in step["refs"]:
                assert ev[r["source"]].split("\n")[r["line"] - 1] == r["text"]


def test_eval_endpoint_matches_offline_run():
    r = c.get("/api/eval").json()
    assert r["passed"] and r["cases"] == 70


def test_eval_floor_is_enforced(monkeypatch):
    monkeypatch.setattr(evaluate, "investigate", lambda inc: {"findings": []})
    assert evaluate.run()["passed"] is False


def test_control_lookup():
    assert c.get("/api/controls/CC6.6").json()["name"] == "Boundary protection"
    assert c.get("/api/controls/XX").status_code == 404
