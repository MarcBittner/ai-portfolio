def _inv(client, sid="bad-rule-push"):
    r = client.post("/api/investigations", json={"scenario": sid})
    assert r.status_code == 200
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Edge router config agent" in client.get("/").text


def test_six_scenarios_three_guided(client):
    s = client.get("/api/scenarios").json()
    assert len(s) == 6
    assert sum(x["guided"] for x in s) == 3


def test_mutating_action_needs_approval_and_is_audited(client):
    inv = _inv(client)
    assert inv["proposal"]["status"] == "pending"
    before = len(client.get("/api/audit").json())
    r = client.post(f"/api/investigations/{inv['id']}/approve")
    assert r.json()["proposal"]["status"] == "executed (simulated)"
    assert len(client.get("/api/audit").json()) == before + 1
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_reject_does_not_execute(client):
    inv = _inv(client, "noisy-tenant")
    r = client.post(f"/api/investigations/{inv['id']}/reject").json()
    assert r["proposal"]["status"] == "rejected"
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_false_alarm_has_nothing_to_approve(client):
    inv = _inv(client, "false-alarm")
    assert inv["proposal"] is None
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_every_evidence_link_resolves(client):
    for sid in ("bad-rule-push", "false-alarm", "cert-expiry"):
        inv = _inv(client, sid)
        for cid in inv["conclusion"]["evidence"]:
            assert client.get(f"/api/investigations/{inv['id']}/cells/{cid}").status_code == 200
        assert client.get(f"/api/skills/{inv['conclusion']['skill']}").status_code == 200


def test_edited_query_reruns_and_bad_edit_is_422(client):
    ok = client.post("/api/query", json={"scenario": "bad-rule-push", "spec": {
        "calc": "error_rate", "group_by": ["rule_version"],
        "where": [{"col": "service", "op": "=", "val": "rest-api"}]}})
    assert ok.status_code == 200
    assert ok.json()["rows"][0]["rule_version"] == "rules-v42"
    bad = client.post("/api/query", json={"scenario": "bad-rule-push",
                                          "spec": {"group_by": ["nope"]}})
    assert bad.status_code == 422


def test_ask_without_a_model_uses_keywords_and_says_so(client):
    r = client.post("/api/ask", json={"scenario": "noisy-tenant",
                                      "question": "which customer has the most errors"})
    body = r.json()
    assert body["source"] == "keywords"
    assert body["spec"]["group_by"] == ["customer_id"]
    assert body["result"]["rows"][0]["customer_id"] == "cust-0042"


def test_unknown_scenario_and_investigation(client):
    assert client.post("/api/investigations", json={"scenario": "x"}).status_code == 404
    assert client.get("/api/investigations/nope").status_code == 404


def test_mcp_lists_read_tools_only_and_runs_a_query(client):
    names = [t["name"] for t in client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]]
    assert names == ["list_incidents", "run_query", "explain_route", "investigate"]
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                  "params": {"name": "run_query", "arguments": {
                                      "scenario": "bad-rule-push", "spec": {"calc": "count"}}}})
    assert "content" in r.json()["result"]
    bad = client.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                    "params": {"name": "approve", "arguments": {}}})
    assert "error" in bad.json()


def test_eval_endpoint_passes_gate(client):
    r = client.get("/api/eval").json()
    assert r["passed"] and r["n"] >= 48
