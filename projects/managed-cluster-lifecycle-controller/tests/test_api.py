def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Managed cluster lifecycle controller" in client.get("/").text


def test_world_and_tenant_isolation(client):
    w = client.get("/api/t/team-research/world").json()
    assert {c["name"] for c in w["clusters"]} == {"agents-prod", "agents-dev"}
    assert client.get("/api/t/team-research/clusters/evals-prod").status_code == 404
    assert client.get("/api/t/team-evals/clusters/evals-prod").status_code == 200
    assert client.get("/api/t/nobody/world").status_code == 404


def test_guided_upgrade_end_to_end(client):
    r = client.post("/api/t/team-research/ask", json={"text": "upgrade agents-prod to 1.31"}).json()
    p = r["proposal"]
    assert p["state"] == "pending" and p["risk"] == "high" and p["plan"]["peak_extra_hosts"] == 1
    base = f"/api/t/team-research/proposals/{p['id']}"
    assert client.post(base + "/apply", json={}).json()["code"] == "not_approved"
    assert client.post(base + "/decide", json={"approver": "agent:operator", "decision": "approve"}).json()["code"] \
        == "agent_cannot_approve"
    assert client.post(base + "/decide", json={"approver": "human:oncall", "decision": "approve"}).json()["ok"]
    assert client.post(base + "/apply", json={"actor": "human:oncall"}).json()["ok"]
    client.post("/api/faults", json={"kind": "reserve_capacity"})
    s = client.post("/api/settle", json={}).json()
    assert s["blocked"] == ["agents-prod"] and not s["invariant_violations"]
    client.post("/api/faults", json={"kind": "release_capacity"})
    s = client.post("/api/settle", json={}).json()
    assert s["blocked"] == [] and not s["invariant_violations"]
    c = client.get("/api/t/team-research/clusters/agents-prod").json()
    assert c["phase"] == "Running" and c["control_plane"] == "1.31"


def test_protected_delete_needs_name(client):
    p = client.post("/api/t/team-research/proposals", json={"kind": "delete", "cluster": "agents-prod"}).json()
    base = f"/api/t/team-research/proposals/{p['id']}"
    client.post(base + "/decide", json={"approver": "human:oncall", "decision": "approve"})
    assert client.post(base + "/apply", json={"actor": "human:oncall"}).json()["code"] == "confirm_name"
    assert client.post(base + "/apply", json={"actor": "agent:operator", "confirm": "agents-prod"}).json()["code"] \
        == "agent_cannot_delete"
    assert client.post(base + "/apply", json={"actor": "human:oncall", "confirm": "agents-prod"}).json()["ok"]


def test_cross_tenant_proposal_not_visible(client):
    p = client.post("/api/t/team-research/ask", json={"text": "upgrade agents-dev to 1.31"}).json()["proposal"]
    r = client.post(f"/api/t/team-evals/proposals/{p['id']}/decide", json={"approver": "human:oncall",
                                                                           "decision": "approve"})
    assert r.json()["code"] == "not_found"


def test_sessions_are_independent_and_reset(client):
    client.post("/api/faults", json={"kind": "reserve_capacity"})
    assert client.get("/api/t/team-research/world").json()["fleet"]["free"] == 0
    other = client.get("/api/t/team-research/world", headers={"x-session": "t2"}).json()
    assert other["fleet"]["free"] == 12
    client.post("/api/reset")
    assert client.get("/api/t/team-research/world").json()["fleet"]["free"] == 12


def test_model_flag_without_gateway_labels_fallback(client):
    r = client.post("/api/t/team-research/ask", json={"text": "upgrade agents-dev to 1.31", "use_model": True}).json()
    assert r["model_opinion"]["used"] is False and r["briefing"]["source"] == "template"


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] == "pass"


def test_events_stream_since(client):
    client.post("/api/faults", json={"kind": "reserve_capacity"})
    e = client.get("/api/events").json()
    assert e["next"] == 1 and client.get("/api/events?since=1").json()["events"] == []
