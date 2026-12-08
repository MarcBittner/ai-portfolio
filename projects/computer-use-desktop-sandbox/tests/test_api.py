import pytest
from fastapi.testclient import TestClient

from desktop_sandbox import agent
from desktop_sandbox.api import app

c = TestClient(app)
SAMPLE = agent.GOALS["download_report"]["text"]


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Try this" in c.get("/").text


def test_run_over_http_end_to_end():
    s = c.post("/api/screens", json={"workspace": "api-test", "variant": "renamed"}).json()
    run = c.post("/api/runs", json={"screen_id": s["id"], "goal": SAMPLE}).json()
    while run["status"] not in ("done", "failed"):
        run = c.post(f"/api/runs/{run['id']}/step").json()
    assert run["status"] == "done" and run["repairs"]
    assert "<svg" in c.get(f"/api/screens/{s['id']}/screenshot.svg").text
    assert any(f.endswith("report.csv") for f in c.get(f"/api/screens/{s['id']}").json()["files"])


def test_takeover_409_and_resume():
    s = c.post("/api/screens", json={}).json()
    assert c.post(f"/api/screens/{s['id']}/takeover").json()["controller"] == "human"
    r = c.post(f"/api/screens/{s['id']}/act", json={"type": "click", "x": 5, "y": 5})
    assert r.status_code == 409
    assert c.post(f"/api/screens/{s['id']}/act", json={"type": "click", "x": 5, "y": 5, "as": "human"}).status_code == 200
    c.post(f"/api/screens/{s['id']}/resume")
    assert c.post(f"/api/screens/{s['id']}/act", json={"type": "click", "x": 5, "y": 5}).status_code == 200


def test_errors_are_clean():
    assert c.get("/api/screens/nope").status_code == 404
    assert c.post("/api/screens", json={"mode": "x"}).status_code == 422
    s = c.post("/api/screens", json={}).json()
    assert c.post("/api/runs", json={"screen_id": s["id"], "goal": "book a flight"}).status_code == 422


def test_eval_endpoint():
    r = c.get("/api/eval").json()
    assert r["gate_ok"] and r["modes"]["replay-heal"]["passed"] == 12


def rpc(method, params=None, mid=1):
    return c.post("/mcp", json={"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


def test_mcp_flow():
    assert rpc("initialize").json()["result"]["serverInfo"]["name"] == "desktop-sandbox"
    names = {t["name"] for t in rpc("tools/list").json()["result"]["tools"]}
    assert {"screen_create", "screen_click", "screen_takeover"} <= names
    import json
    made = json.loads(rpc("tools/call", {"name": "screen_create", "arguments": {}}).json()["result"]["content"][0]["text"])
    sid = made["id"]
    rpc("tools/call", {"name": "screen_takeover", "arguments": {"screen_id": sid}})
    blocked = rpc("tools/call", {"name": "screen_click", "arguments": {"screen_id": sid, "x": 1, "y": 1}}).json()["result"]
    assert blocked["isError"] and "human" in blocked["content"][0]["text"]
    assert rpc("nope").json()["error"]["code"] == -32601
    assert c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    assert rpc("tools/call", {"name": "bogus"}).json()["error"]["code"] == -32602


@pytest.mark.parametrize("path", ["/api/meta", "/api/cache"])
def test_gets(path):
    assert c.get(path).status_code == 200
