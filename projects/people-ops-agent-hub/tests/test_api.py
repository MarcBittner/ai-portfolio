def rpc(client, role, method, params=None):
    return client.post("/mcp", headers={"x-role": role}, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).json()


def call(client, role, name):
    return rpc(client, role, "tools/call", {"name": name, "arguments": {}})


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200


def test_mcp_lists_tools(client):
    names = {t["name"] for t in rpc(client, "leadership", "tools/list")["result"]["tools"]}
    assert names == {"list_candidates", "list_employees", "record_issues", "okr_dashboard"}


def test_leadership_gets_aggregates_but_not_people_rows(client):
    assert call(client, "leadership", "okr_dashboard")["result"]["structuredContent"]["result"]["headcount"] == 9
    assert call(client, "leadership", "list_candidates")["error"]["code"] == -32001
    assert call(client, "leadership", "record_issues")["result"]["structuredContent"]["result"]["count"] >= 5


def test_salary_only_for_people_ops(client):
    ops = call(client, "people_ops", "list_candidates")["result"]["structuredContent"]["result"][0]
    mgr = call(client, "hiring_manager", "list_candidates")["result"]["structuredContent"]["result"][0]
    assert "salary_expectation" in ops and "salary_expectation" not in mgr and "interview_notes" in mgr


def test_ratings_hidden_from_hiring_manager(client):
    rows = call(client, "hiring_manager", "list_employees")["result"]["structuredContent"]["result"]
    assert all("performance_rating" not in r for r in rows)


def test_denials_are_audited_and_unknowns_rejected(client):
    call(client, "leadership", "list_employees")
    assert any(a["action"] == "denied" for a in client.get("/api/outbox").json()["audit"])
    assert rpc(client, "nobody", "tools/list")["error"]["code"] == -32001
    assert call(client, "people_ops", "drop_table")["error"]["code"] == -32602
    assert rpc(client, "people_ops", "bogus")["error"]["code"] == -32601


def test_webhook_flow_and_duplicate(client):
    first = client.post("/webhooks/offer-accepted", json={"event_id": "e1", "candidate": "c02"}).json()
    assert first["duplicate"] is False and first["first_reminders"] >= 2
    assert client.post("/webhooks/offer-accepted", json={"event_id": "e1", "candidate": "c02"}).json()["duplicate"] is True
    assert client.post("/webhooks/offer-accepted", json={"event_id": "e9", "candidate": "c05"}).status_code == 422


def test_screen_time_off_onboarding_routes(client):
    assert client.post("/api/screen", json={"candidate": "c01"}).json()["advance"] is True
    assert client.post("/api/screen", json={"candidate": "zz"}).status_code == 404
    assert client.post("/api/time-off", json={"employee": "e04", "start": "2026-12-22", "end": "2026-12-24"}).json()["decision"] == "escalate"
    assert client.post("/api/time-off", json={"employee": "e04", "start": "2026-12-25", "end": "2026-12-24"}).status_code == 422
    assert client.post("/api/onboarding", json={"employee": "e01"}).status_code == 404


def test_eval_route(client):
    assert client.get("/api/eval").json()["gate"] is True
    assert client.get("/api/eval?current=screen-v2&candidate=screen-v1").json()["gate"] is False
    assert client.get("/api/eval?current=x").status_code == 404
