import pytest
from fastapi.testclient import TestClient

from rollout_kit import api

H = {"x-session": "t1"}


@pytest.fixture
def c(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.TENANTS.clear()
    return TestClient(api.app)


def test_health_and_index(c):
    assert c.get("/health").json()["ok"]
    assert "supply-chain-policy-rollout-kit" in c.get("/").text


def test_scan_and_explain_offline_label(c):
    r = c.post("/api/scan", json={"repo": "payments-api"}, headers=H).json()
    assert r["counts"]["block"] >= 3
    e = c.post("/api/explain", json={"repo": "payments-api", "name": "reqeusts"}, headers=H).json()
    assert e["tier"] == "offline" and "imitates requests" in e["text"]
    assert c.post("/api/explain", json={"repo": "payments-api", "name": "flask"}, headers=H).status_code == 409


def test_scan_pasted_and_bad(c):
    r = c.post("/api/scan", json={"manifest": "requests==2.32.3\nreqeusts==2.31.0"}, headers=H).json()
    assert r["counts"]["block"] == 1
    assert c.post("/api/scan", json={"manifest": "{bad"}, headers=H).status_code == 422
    assert c.post("/api/scan", json={}, headers=H).status_code == 400


def test_rule_flow_with_approval_gate(c):
    d = c.post("/api/rule/draft", json={"text": "Anything copyleft we ship to customers needs a ticket"},
               headers=H).json()
    assert d["rule"]["id"] == "copyleft_shipped" and d["tier"] == "offline"
    dr = c.post("/api/rule/dry-run", json={"rule": d["rule"]}, headers=H).json()
    assert dr["before"]["tuned"]["recall"] < dr["after"]["tuned"]["recall"] == 1.0
    assert c.post("/api/rule/apply", json={"rule": d["rule"], "approver": "fde"}, headers=H).json()["detail"].startswith("the author")
    assert c.post("/api/rule/apply", json={"rule": d["rule"], "approver": ""}, headers=H).status_code == 403
    ok = c.post("/api/rule/apply", json={"rule": d["rule"], "approver": "sec-lead"}, headers=H)
    assert ok.status_code == 200 and ok.json()["score"]["missed"] == []
    assert c.post("/api/rule/apply", json={"rule": d["rule"], "approver": "sec-lead"}, headers=H).status_code == 409
    other = {"x-session": "t2"}
    assert c.get("/api/state", headers=other).json()["rules"][-1]["id"] != "copyleft_shipped"


def test_bad_rule_is_422(c):
    bad = {"id": "r_one", "action": "warn", "when": [{"field": "secrets", "op": "==", "value": True}]}
    assert c.post("/api/rule/dry-run", json={"rule": bad}, headers=H).status_code == 422
    assert c.post("/api/rule/draft", json={"text": "make coffee"}, headers=H).json()["rule"] is None


def test_webhook_modes(c):
    key = next(x["key"] for x in c.get("/api/alerts", headers=H).json()["rows"] if x["bucket"] == "page")
    s = lambda m: c.post("/api/webhook/send", json={"key": key, "mode": m}, headers=H).json()  # noqa: E731
    assert s("ok")["status_code"] == 200
    assert s("replay")["response"]["status"] == "duplicate"
    t = s("tamper")
    assert t["status_code"] == 401
    assert len(t["outbox"]) == 1


def test_real_hook_endpoint(c):
    from rollout_kit import hook
    body = hook.payload({"repo": "r", "pkg": "p", "rule": "x", "bucket": "page", "why": "w"}, "z9")
    good = {**H, "x-signature": hook.sign(body), "x-delivery-id": "z9"}
    assert c.post("/hooks/alerts", content=body, headers=good).status_code == 200
    assert c.post("/hooks/alerts", content=body, headers={**H, "x-delivery-id": "z9"}).status_code == 401


def test_playbook(c):
    p = c.get("/api/playbook", headers=H).json()
    assert "## 2. Policy in force" in p["markdown"] and p["tier"] == "offline"
    assert "tinyid" in p["markdown"]
