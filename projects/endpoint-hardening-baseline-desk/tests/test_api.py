import json

import pytest
from fastapi.testclient import TestClient

from ehb import api, gateway
from ehb.engine import BY_ID, HOSTS


@pytest.fixture()
def client():
    api.AUDIT.clear()
    return TestClient(api.app)


def scan(client, name="APP-SRV-02"):
    return client.post("/api/scan", json={"host": name}).json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Endpoint hardening baseline desk" in client.get("/").text
    assert "Get-NetFirewallProfile" in client.get("/collector.ps1").text


def test_scan_unknown_and_bad_export(client):
    assert client.post("/api/scan", json={"host": "nope"}).status_code == 404
    assert client.post("/api/scan", json={"export": "{"}).status_code == 422
    assert client.post("/api/scan", json={"export": "{}"}).status_code == 422
    bad = dict(HOSTS[0], local_admins=5)
    assert client.post("/api/scan", json={"export": json.dumps(bad)}).status_code == 422


def test_pasted_export_is_scanned(client):
    r = client.post("/api/scan", json={"export": json.dumps(dict(HOSTS[0], smb1=True, name="X"))}).json()
    assert r["undecided"] == ["W05"] and r["host"]["name"] == "X"


def test_report_locked_until_decided_and_approval_simulates_fix(client):
    a = scan(client)
    assert client.get(f"/api/scan/{a['id']}/report").status_code == 409
    first = a["undecided"][0]
    r = client.post(f"/api/scan/{a['id']}/decide", json={"control": first, "action": "approve", "reviewer": "QA"}).json()
    assert first not in r["undecided"]
    assert next(f for f in r["findings"] if f["id"] == first)["simulated"]
    for cid in r["undecided"]:
        act = {"control": cid, "action": "reject", "reason": "accepted risk, ticket open"}
        assert client.post(f"/api/scan/{a['id']}/decide", json=act).status_code == 200
    rep = client.get(f"/api/scan/{a['id']}/report")
    assert rep.status_code == 200 and "dry run, not executed" in rep.text and "Decision: reject" in rep.text
    assert len(client.get("/api/audit").json()) == len(a["undecided"])


def test_reject_needs_reason_and_decided_control_is_gone(client):
    a = scan(client)
    cid = a["undecided"][0]
    assert client.post(f"/api/scan/{a['id']}/decide", json={"control": cid, "action": "reject"}).status_code == 422
    assert client.post(f"/api/scan/{a['id']}/decide", json={"control": "W99", "action": "approve"}).status_code == 404


def fake_chat(text, tier="fallback"):
    return lambda *a, **k: {"text": text, "tier": tier, "label": "small model", "model": "m", "ms": 5}


def run_draft(client, a, cid):
    job = client.post(f"/api/scan/{a['id']}/draft/{cid}").json()["job"]
    for _ in range(50):
        j = client.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            return j
    raise AssertionError("draft did not finish")


def test_draft_accepted_then_used(client, monkeypatch):
    a = scan(client)
    monkeypatch.setattr(gateway, "chat", fake_chat("```\n" + BY_ID["W05"]["standard"] + "\n```"))
    j = run_draft(client, a, "W05")
    assert j["ok"] and j["model"]["tier"] == "fallback"
    r = client.post(f"/api/scan/{a['id']}/decide", json={"control": "W05", "action": "approve", "use_draft": True}).json()
    assert "model script (fallback tier)" in r["decisions"]["W05"]["source"]


def test_unsafe_and_offline_drafts_are_not_used(client, monkeypatch):
    a = scan(client)
    monkeypatch.setattr(gateway, "chat", fake_chat("Set-SmbServerConfiguration -EnableSMB1Protocol $true"))
    j = run_draft(client, a, "W05")
    assert not j["ok"] and "rejected" in j["note"].lower() and a["drafts"] == {}
    monkeypatch.setattr(gateway, "chat", fake_chat("anything", tier="offline"))
    assert "offline tier" in run_draft(client, a, "W05")["note"]
    assert api.COUNTERS["scripts_rejected"] >= 1


def test_gateway_error_falls_back(client, monkeypatch):
    a = scan(client)

    def boom(*a, **k):
        raise RuntimeError("gateway unreachable")
    monkeypatch.setattr(gateway, "chat", boom)
    assert "standard script stands" in run_draft(client, a, "W05")["note"]


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"]["pass"]
