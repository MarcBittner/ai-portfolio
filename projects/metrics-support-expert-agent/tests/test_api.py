def _inv(client, sid="cardinality-explosion"):
    r = client.post("/api/investigations", json={"scenario": sid})
    assert r.status_code == 200
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Metrics support expert" in client.get("/").text


def test_six_scenarios_three_guided(client):
    s = client.get("/api/scenarios").json()
    assert len(s) == 6 and sum(bool(x["guided"]) for x in s) == 3
    assert all(x["ticket"]["query"] for x in s)


def test_mutating_action_needs_approval_and_is_audited(client):
    inv = _inv(client)
    assert inv["proposal"]["status"] == "pending"
    before = len(client.get("/api/audit").json())
    r = client.post(f"/api/investigations/{inv['id']}/approve")
    assert r.json()["proposal"]["status"] == "approved (simulated)"
    assert len(client.get("/api/audit").json()) == before + 1
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_reject_and_no_action_cases(client):
    inv = _inv(client, "pod-churn")
    assert client.post(f"/api/investigations/{inv['id']}/reject").json()[
        "proposal"]["status"] == "rejected"
    gaps = _inv(client, "graph-gaps")
    assert client.post(f"/api/investigations/{gaps['id']}/approve").status_code == 409


def test_explain_endpoint_and_edit(client):
    body = {"scenario": "slow-dashboard", "query": 'sum(rate(http_requests_total[5m]))',
            "range": "1h", "step": "1m"}
    cheap = client.post("/api/explain", json=body).json()
    wide = client.post("/api/explain", json={**body, "range": "30d"}).json()
    assert wide["samples_scanned"] > cheap["samples_scanned"] * 100


def test_narrate_endpoint_labels_tier(client):
    inv = _inv(client, "graph-gaps")
    n = client.post(f"/api/investigations/{inv['id']}/narrate").json()
    assert n["source"] == "deterministic" and n["label"]


def test_eval_and_skills_endpoints(client):
    assert client.get("/api/eval").json()["passed"] is True
    assert len(client.get("/api/skills").json()) == 6
    assert client.get("/api/skills/nope").status_code == 404


def test_mcp_tools(client):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert {t["name"] for t in r["result"]["tools"]} == {
        "list_tickets", "explain_query", "investigate"}
    call = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
        "name": "explain_query", "arguments": {"scenario": "bogus", "query": "x"}}}).json()
    assert call["result"]["isError"]
