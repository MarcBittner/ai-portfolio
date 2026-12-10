import json

from fastapi.testclient import TestClient

from jobgate.api import app

client = TestClient(app)


def head(name):
    return {"x-session": name}


def rpc(method, params=None, session="mcp"):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post("/mcp", json=body, headers=head(session)).json()


def test_pages():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Agent job change gate" in client.get("/").text


def test_guided_path():
    h = head("walk")
    body = {
        "agent": "finance-ops-agent",
        "request": "Move the vendor payment run to 04:00",
        "use_model": False,
    }
    p = client.post("/api/ask", json=body, headers=h).json()["proposal"]
    assert p["status"] == "needs_approval"
    url = f"/api/proposals/{p['id']}/decision"
    r = client.post(url, json={"approver": "finance-controller"}, headers=h)
    assert r.json()["status"] == "applied"
    assert client.post("/api/audit/tamper", headers=h).json()["ok"] is False
    assert client.get("/api/state", headers=h).json()["audit"]["ok"] is True


def test_visitors_do_not_share_state():
    body = {"agent": "finance-ops-agent", "request": "Give the FX rates load 2 retries"}
    client.post("/api/ask", json={**body, "use_model": False}, headers=head("a"))
    assert client.get("/api/state", headers=head("b")).json()["version"] == 1


def test_mcp_offers_no_way_to_approve():
    names = [t["name"] for t in rpc("tools/list")["result"]["tools"]]
    assert names == ["list_jobs", "propose_change"]
    assert "error" in rpc("tools/call", {"name": "approve_change"})


def test_mcp_propose_goes_through_policy():
    ops = [{"op": "set_retries", "job": "vendor_payments", "value": 3}]
    r = rpc("tools/call", {"name": "propose_change", "arguments": {"operations": ops}})
    assert json.loads(r["result"]["content"][0]["text"])["status"] == "blocked"
