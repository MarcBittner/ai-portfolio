from fastapi.testclient import TestClient

from toolgate.api import create_app

HEADERS = {"accept": "application/json, text/event-stream"}


def rpc(client, method, params):
    r = client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers=HEADERS)
    assert r.status_code == 200
    return r.json()["result"]


def test_public_mcp_endpoint_lists_tools_and_acts_read_only():
    with TestClient(create_app()) as client:
        names = {t["name"] for t in rpc(client, "tools/list", {})["tools"]}
        assert {"get_service_health", "rollback_release"} <= names
        out = rpc(client, "tools/call", {"name": "restart_service", "arguments": {"service": "render-scheduler"}})
        assert '"denied"' in out["content"][0]["text"]


def test_page_state_approval_and_metrics(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(create_app()) as client:
        assert "agent" in client.get("/").text
        held = client.post("/api/agent/triage").json()["steps"][-1]
        assert client.post(f"/api/approvals/{held['approval']}", json={"approve": True}).status_code == 200
        assert client.post(f"/api/approvals/{held['approval']}", json={"approve": True}).status_code == 404
        assert client.get("/api/state").json()["chain_ok"]
        assert 'decision="held"' in client.get("/metrics").text
