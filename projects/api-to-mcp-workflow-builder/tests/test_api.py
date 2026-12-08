from fastapi.testclient import TestClient

from mcp_workflow_builder import api, llm
from mcp_workflow_builder.data import PROMPTS

c = TestClient(api.app)


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "API to MCP workflow builder" in c.get("/").text


def test_spec_endpoint():
    s = c.get("/api/spec").json()
    assert len(s["tools"]) == 6 and "order.delayed" in s["events"] and len(s["prompts"]) == 4


def test_plan_abstain_and_422_on_bad_workflow():
    p = c.post("/api/plan", json={"prompt": PROMPTS[3]["text"]}).json()
    assert p["abstain"] and p["gap"]
    r = c.post("/api/access", json={"workflow": {"trigger": {"event": "x"}, "steps": []}})
    assert r.status_code == 422


def test_kit_launch_ready_with_gaps():
    wf = c.post("/api/plan", json={"prompt": PROMPTS[0]["text"]}).json()["workflow"]
    k = c.post("/api/kit", json={"workflow": wf}).json()
    assert k["launch_ready"] and k["scopes_needed"] == ["customers:read", "notify:write",
                                                         "orders:read", "tickets:write"]
    assert any(g["id"] == "idempotency:create_ticket" for g in k["gaps"])


def test_model_plan_rejected_when_invalid(monkeypatch):
    bad = '{"name":"x","trigger":{"event":"order.delayed"},"steps":[{"id":"s1","tool":"delete_order","args":{}}]}'
    monkeypatch.setattr(api, "plan_model", lambda p, v="": (
        __import__("mcp_workflow_builder.planner", fromlist=["x"]).extract_json(bad),
        llm.Reply(bad, "fallback", "small fallback model (Qwen2.5-3B, CPU)")))
    p = c.post("/api/plan", json={"prompt": PROMPTS[0]["text"], "use_llm": True}).json()
    assert "rejected it" in p["model_note"] and p["source"].startswith("offline")
    assert p["workflow"]["steps"][0]["tool"] == "get_order"


def test_model_plan_used_when_valid(monkeypatch):
    good = ('{"name":"m","trigger":{"event":"order.created"},"steps":[{"id":"s1","tool":"get_order",'
            '"args":{"order_id":"{{event.order_id}}"}}]}')
    monkeypatch.setattr(api, "plan_model", lambda p, v="": (
        __import__("mcp_workflow_builder.planner", fromlist=["x"]).extract_json(good),
        llm.Reply(good, "fallback", "small fallback model (Qwen2.5-3B, CPU)")))
    p = c.post("/api/plan", json={"prompt": PROMPTS[0]["text"], "use_llm": True}).json()
    assert p["workflow"]["name"] == "m" and "small fallback" in p["source"]
