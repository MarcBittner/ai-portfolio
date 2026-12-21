import json

from conftest import auth
from gw import make_gateway


def gw_url(reply):
    return "http://127.0.0.1:" + str(make_gateway(reply).server_address[1])


def test_health(client):
    assert client.get("/health").json()["ok"] is True


def test_budget_needs_finance_role(client):
    assert client.put("/api/budgets/ci-build", json={"amount": 5}).status_code == 401
    assert client.put("/api/budgets/ci-build", json={"amount": 5}, headers=auth(client, "engineer")).status_code == 403
    assert client.put("/api/budgets/ci-build", json={"amount": 31000}, headers=auth(client, "finance")).status_code == 200


def test_tampered_token_rejected(client):
    h = auth(client, "finance")
    h["authorization"] = h["authorization"][:-3] + "abc"
    assert client.put("/api/budgets/ci-build", json={"amount": 5}, headers=h).status_code == 401


def test_ingest_needs_key_and_reports_bad_rows(client):
    good = {"ChargePeriodStart": "2026-12-18", "SubAccountName": "ci-build", "ServiceName": "Compute", "SkuId": "x", "BilledCost": 3, "ChargeCategory": "Usage"}
    assert client.post("/api/ingest", json={"rows": [good]}, headers={"x-api-key": "guess"}).status_code == 401
    r = client.post("/api/ingest", json={"rows": [good, {**good, "BilledCost": -1}]}, headers={"x-api-key": "demo-ingest-key"}).json()
    assert r["accepted"] == 1 and r["rejected"][0]["row"] == 1


def test_followup_flow_without_model(client):
    h = auth(client, "engineer")
    aid = "a-data-lake-network"
    assert client.post(f"/api/anomalies/{aid}/resolve", json={"cause": "x"}, headers=h).status_code == 409
    assert client.post(f"/api/anomalies/{aid}/assign", json={"assignee": "dev.patel"}, headers=h).status_code == 200
    e = client.post(f"/api/anomalies/{aid}/explain").json()
    assert e["source"] == "rule-based" and "internet-egress-gb" in e["text"]
    assert client.post(f"/api/anomalies/{aid}/resolve", json={"cause": "backfill job"}, headers=h).json()["status"] == "resolved"


def test_agent_proposal_requires_approval_then_accepts_saving(client):
    h = auth(client, "engineer")
    p = client.post("/api/anomalies/a-inference-platform-compute/agent", headers=h).json()
    assert p["proposal"]["tool"] == "propose_optimization" and p["proposal"]["args"] == {"rec_id": "R1"}
    assert next(r for r in client.get("/api/recommendations").json() if r["id"] == "R1")["status"] == "proposed"
    assert client.post(f"/api/proposals/{p['id']}/approve", headers=h).json()["state"] == "approved"
    assert next(r for r in client.get("/api/recommendations").json() if r["id"] == "R1")["status"] == "accepted"
    assert client.post(f"/api/proposals/{p['id']}/approve", headers=h).status_code == 409


def test_bad_model_tool_call_is_rejected_and_replaced(client, monkeypatch):
    bad = json.dumps({"tool": "delete_account", "args": {"team": "ci-build"}, "reason": "cut cost"})
    monkeypatch.setenv("LLM_GATEWAY_URL", gw_url(bad))
    p = client.post("/api/anomalies/a-inference-platform-compute/agent", headers=auth(client, "engineer")).json()
    assert p["rejected"]["reason"].startswith("unknown tool")
    assert p["source"] == "rule-based"


def test_model_explanation_with_invented_figure_is_replaced(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", gw_url("It cost $999,999 more."))
    e = client.post("/api/anomalies/a-data-lake-network/explain").json()
    assert e["source"] == "rule-based" and "999,999" in e["note"]


def test_model_explanation_accepted_when_figures_match(client, monkeypatch):
    a = next(x for x in client.get("/api/anomalies").json() if x["id"] == "a-data-lake-network")
    text = f"Egress jumped to ${a['latest_daily']:,.0f} a day; check the backfill."
    monkeypatch.setenv("LLM_GATEWAY_URL", gw_url(text))
    e = client.post("/api/anomalies/a-data-lake-network/explain").json()
    assert e["source"] == "model" and e["label"] == "small CPU model"


def test_change_check_endpoint(client):
    r = client.post("/api/change-check", json={"team": "inference-platform", "resources": [{"sku": "gpu-h100-hour", "quantity": 8}]}).json()
    assert r["verdict"] == "block" and r["comment"]["source"] == "rule-based"
    assert client.post("/api/change-check", json={"team": "nope", "resources": []}).status_code == 404
