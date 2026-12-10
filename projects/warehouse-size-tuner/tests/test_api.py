import json

from gw import make_gateway


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_warehouses_listed_with_profile(client):
    w = client.get("/api/warehouses").json()
    assert [x["name"] for x in w] == ["BI_DASHBOARDS", "ADHOC_ANALYST", "ETL_NIGHTLY"]
    assert w[0]["queries"] > 100 and "query_history" in w[0]["profile_sql"]


def test_tune_approve_audit(client):
    r = client.post("/api/tune", json={"warehouse": "BI_DASHBOARDS"}).json()
    assert r["chosen"] == "deterministic" and len(r["rollout"]) == 3
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 200
    assert client.post("/api/decide", json={"run": r["id"], "approve": False}).status_code == 409
    assert any(a["warehouse"] == "BI_DASHBOARDS" for a in client.get("/api/audit").json())


def test_abstain_has_nothing_to_approve(client):
    r = client.post("/api/tune", json={"warehouse": "ETL_NIGHTLY"}).json()
    assert r["abstain"] and r["chosen"] is None
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 404


def test_unknown_warehouse(client):
    assert client.post("/api/tune", json={"warehouse": "NOPE"}).status_code == 404


def test_model_unavailable_is_labelled(client):
    r = client.post("/api/tune", json={"warehouse": "ADHOC_ANALYST", "use_model": True}).json()
    assert "No usable model answer" in r["model"]["label"] and r["chosen"] == "deterministic"


def test_model_good_proposal_replayed_and_chosen(client, monkeypatch):
    srv = make_gateway(json.dumps({"size": "MEDIUM", "auto_suspend": 120}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"warehouse": "ADHOC_ANALYST", "use_model": True}).json()
    assert r["chosen"] == "model" and "small CPU model" in r["model"]["tier"]
    assert "AUTO_SUSPEND = 120" in r["rollout"][0]["sql"]


def test_model_spilling_proposal_rejected(client, monkeypatch):
    srv = make_gateway(json.dumps({"size": "XSMALL", "auto_suspend": 60}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"warehouse": "BI_DASHBOARDS", "use_model": True}).json()
    assert r["chosen"] == "deterministic" and "spill" in r["model"]["label"]


def test_model_garbage_reply(client, monkeypatch):
    srv = make_gateway("sorry, I cannot")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"warehouse": "BI_DASHBOARDS", "use_model": True}).json()
    assert r["chosen"] == "deterministic" and r["model"]["result"] is None


def test_bad_proposals_endpoint(client):
    for b in client.get("/api/bad-proposals").json():
        assert client.post("/api/bad-proposals", json={"id": b["id"]}).json()["accepted"] is False


def test_eval_gate(client):
    e = client.get("/api/eval").json()
    assert e["gate"] and e["total"] == 7
