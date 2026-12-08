from fastapi.testclient import TestClient

from llm_inference_router.api import create_app

c = TestClient(create_app(live=False))


def chat(content, **kw):
    return c.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": content}], **kw})


def setup_function():
    c.post("/api/reset")


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "llm-inference-router" in c.get("/").text


def test_openai_contract():
    r = chat("Classify the severity of this alert: disk 91%")
    assert r.status_code == 200
    d = r.json()
    assert d["object"] == "chat.completion" and d["choices"][0]["message"]["role"] == "assistant"
    assert d["model"] in [m["id"] for m in c.get("/v1/models").json()["data"]]
    assert d["x_router"]["outcome"] == "routed"


def test_policy_block_http_422():
    r = chat("my card is 4111 1111 1111 1111")
    assert r.status_code == 422 and r.json()["error"]["code"] == "pii-card"
    assert c.get("/api/stats").json()["routed"] == 0


def test_bad_inputs():
    assert c.post("/v1/chat/completions", json={"messages": []}).status_code == 400
    assert chat("hi", model="nope").status_code == 404
    assert chat("hi", objective="nope").status_code == 400


def test_fallback_over_http():
    first = c.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "route_preview",
                "arguments": {"prompt": "Classify this alert: q", "objective": "cheapest"},
            },
        },
    ).json()
    import json

    top = json.loads(first["result"]["content"][0]["text"])["ranking"][0]["provider"]
    c.post("/api/failure", json={"provider": top, "failing": True})
    d = chat("Classify this alert: q", objective="cheapest").json()
    assert d["model"] != top and len(d["x_router"]["attempts"]) == 2


def test_decision_replay_endpoint():
    chat("Classify this alert: r")
    d = c.get("/api/decision/1").json()
    assert d["replay"]["reproduced"] is True


def test_replay_stream_and_stats():
    s = c.post("/api/replay-stream?n=30").json()
    assert s["requests"] == 30 and s["saved_pct"] > 0


def test_mcp_handshake_and_tools():
    def rpc(method, params=None, i=1):
        return c.post("/mcp", json={"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}}).json()

    assert rpc("initialize")["result"]["serverInfo"]["name"] == "llm-inference-router"
    names = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
    assert names == {"get_routing_stats", "list_providers", "explain_decision", "route_preview"}
    chat("Classify this alert: m")
    out = rpc("tools/call", {"name": "explain_decision", "arguments": {"id": 1}})["result"]
    assert not out["isError"] and "reproduced" in out["content"][0]["text"]
    assert rpc("tools/call", {"name": "explain_decision", "arguments": {"id": 99}})["result"]["isError"]
    assert rpc("nope")["error"]["code"] == -32601
    assert c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
