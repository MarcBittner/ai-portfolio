import pytest
from fastapi.testclient import TestClient

from spp import api, gateway


@pytest.fixture()
def c():
    return TestClient(api.app)


@pytest.fixture()
def wid(c):
    return c.post("/api/ws").json()["id"]


def test_health_and_page(c):
    assert c.get("/health").json()["status"] == "ok"
    assert "Security and privacy program cockpit" in c.get("/").text


def test_unknown_workspace_404(c):
    assert c.get("/api/ws/nope/board").status_code == 404


def test_risk_decision_flow_and_errors(c, wid):
    r = c.post(f"/api/ws/{wid}/risks/K5/decide", json={"action": "accept", "who": "Exec", "days": 90})
    assert r.status_code == 200 and r.json()["decision"]["action"] == "accept"
    bad = c.post(f"/api/ws/{wid}/risks/K4/decide", json={"action": "treat", "who": "x", "days": 30, "note": ""})
    assert bad.status_code == 422
    assert c.post(f"/api/ws/{wid}/risks/K4/decide", json={"action": "bogus"}).status_code == 422
    audit = c.get(f"/api/ws/{wid}/audit").json()
    assert audit["chain_ok"] and len(audit["entries"]) == 1


def test_workspaces_are_isolated(c):
    a, b = c.post("/api/ws").json()["id"], c.post("/api/ws").json()["id"]
    c.post(f"/api/ws/{a}/dsars/DS-1050/advance", json={})
    assert c.get(f"/api/ws/{a}/audit").json()["entries"]
    assert not c.get(f"/api/ws/{b}/audit").json()["entries"]


def test_vendor_rule_over_http(c, wid):
    assert c.post(f"/api/ws/{wid}/vendors/V3/decide", json={"action": "approve", "who": "Reviewer"}).status_code == 422
    ok = c.post(f"/api/ws/{wid}/vendors/V3/decide", json={"action": "reject", "who": "Reviewer"})
    assert ok.status_code == 200


def test_breach_endpoint(c):
    assert c.get("/api/breach/b1").json()["rows"]
    assert c.get("/api/breach/zz").status_code == 404


def test_summary_without_gateway_leaves_memo_unchanged(c, wid, monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    job = c.post(f"/api/ws/{wid}/summary").json()["job"]
    for _ in range(200):
        j = c.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert not j["ok"] and "Model not used" in j["note"]
    assert "model-drafted" not in c.get(f"/api/ws/{wid}/memo").text


def test_summary_accepted_when_model_text_passes_check(c, wid, monkeypatch):
    b = c.get(f"/api/ws/{wid}/board").json()
    text = (f"Posture is {b['overall']} of 100 with {b['risks_over_appetite']} risks over appetite, {b['dsar_overdue']} overdue requests, "
            f"{b['pia_missing']} activities without a PIA and {b['vendors_critical']} critical vendors.")
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": text, "tier": "fallback", "label": "", "model": "m", "ms": 1})
    job = c.post(f"/api/ws/{wid}/summary").json()["job"]
    for _ in range(200):
        j = c.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert j["ok"] and "model-drafted" in c.get(f"/api/ws/{wid}/memo").text
