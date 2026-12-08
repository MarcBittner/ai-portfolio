from conftest import ANALYST, VIEWER


def test_health_and_index(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["tools"] == 6
    assert "Governed analysis" in client.get("/").text


def test_mcp_over_http(client):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "describe_dataset", "arguments": {"dataset": "orders"}}}
    assert client.post("/mcp", json=body).json()["error"]["code"] == -32001
    r = client.post("/mcp", json=body, headers=ANALYST).json()["result"]
    assert not r["isError"] and "customer_email" in r["content"][0]["text"]
    body["params"] = {"name": "publish_report", "arguments": {"title": "a", "body": "b"}}
    assert client.post("/mcp", json=body, headers=VIEWER).json()["result"]["isError"]
    assert client.post("/mcp", content=b"{bad").status_code == 400


def test_ask_endpoint(client):
    d = client.post("/api/ask", json={"question": "How many orders came through the store channel?"}).json()
    assert d["route"] == "code" and d["model_calls"] == 0
    assert client.post("/api/ask", json={"question": "hello there", "token": "x"}).status_code == 422
    assert client.post("/api/ask", json={"question": "hi"}).status_code == 422


def test_replay_and_audit_endpoints(client):
    d = client.post("/api/ask", json={"question": "How many visits were in the treated arm?"}).json()
    seq = d["calls"][0]["run"]["seq"]
    assert client.get(f"/api/replay/{seq}").json()["identical"]
    a = client.get("/api/audit").json()
    assert a["chain"]["ok"] and a["rows"]
    assert client.get("/api/samples").json()["questions"]
    assert client.post("/api/eval").json()["gate"] == "pass"
    assert client.post("/api/redteam").json()["blocked"] >= 10
