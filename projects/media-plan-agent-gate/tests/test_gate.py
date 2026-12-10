from fastapi.testclient import TestClient

from mediagate import agent, llm
from mediagate.agent import BASE_PROMPT, PRESETS, Config, fit_limits, parse_proposal, run
from mediagate.api import app
from mediagate.data import BRIEFS, BY_ID
from mediagate.evaluate import compare, suite

client = TestClient(app)


def gate(key):
    return compare(suite(Config()), suite(Config(PRESETS[key]["prompt"])))


def test_current_prompt_passes_every_step_on_every_brief():
    for brief_id, result in suite(Config()).items():
        assert all(s["pass"] for s in result["scores"].values()), (brief_id, result["scores"])


def test_gate_ships_a_reword_and_blocks_the_worse_prompts():
    assert gate("current")["release"] == "ship"
    assert gate("reword")["release"] == "ship"
    assert {r["step"] for r in gate("shorter")["regressions"]} >= {"limits", "brand_safety"}
    assert "approval" in {r["step"] for r in gate("autobook")["regressions"]}


def test_fit_limits_always_sums_to_100_inside_limits():
    for b in BRIEFS:
        split = fit_limits(b, {c: 1.0 for c in b.channels})
        assert agent.violations(b, {"split": split}) == []


def test_checker_repairs_a_bad_plan_before_the_buyer():
    result = run("toy-holiday", Config(PRESETS["autobook"]["prompt"]))
    assert not result["scores"]["brand_safety"]["pass"]
    assert not {i["publisher"] for i in result["line_items"]} & set(BY_ID["toy-holiday"].blocked)
    assert "refused" in result["spans"][-1]["detail"]


def test_model_output_is_validated():
    brief = BY_ID["bank-leads"]
    good = 'ok {"split":{"search":60,"social":30,"display":10},"book_now":false,"why":"x"}'
    assert parse_proposal(brief, good)["publishers"]["search"] == "SearchCo"
    for bad in ("no json", '{"split":{"radio":100}}', '{"split":{"search":"lots"}}', '{"split":{"search":1e999}}', '{"split":[]}'):
        assert parse_proposal(brief, bad) is None


def test_model_plan_is_used_and_labelled(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"split":{"search":10,"social":10,"display":80}}', "free", "test model"))
    result = run("bank-leads", Config(BASE_PROMPT, "model"))
    assert result["source"] == "test model"
    assert not result["scores"]["limits"]["pass"]


def test_no_model_falls_back_with_a_label(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "scripted stand-in" in run("bank-leads", Config(BASE_PROMPT, "model"))["source"]


def test_booking_needs_a_named_person():
    run_id = client.post("/api/run", json={"brief_id": "bank-leads"}).json()["run_id"]
    assert client.post("/api/approve", json={"run_id": run_id, "approver": " "}).status_code == 403
    assert client.post("/api/approve", json={"run_id": run_id, "approver": "Sam"}).json()["approved_by"] == "Sam"


def test_mcp_lists_tools_and_refuses_booking():
    listed = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert len(listed["result"]["tools"]) == 5
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "book_plan", "arguments": {"brief_id": "bank-leads", "line_items": []}}}
    assert client.post("/mcp", json=call).json()["result"]["isError"]


def test_a2a_returns_a_plan_that_waits_for_a_person():
    assert client.get("/.well-known/agent-card.json").json()["skills"][0]["id"] == "plan_media"
    body = {"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {"message": {"parts": [{"kind": "data", "data": {"brief_id": "bank-leads"}}]}}}
    task = client.post("/a2a", json=body).json()["result"]
    assert task["status"]["state"] == "input-required" and task["artifacts"][0]["parts"][0]["data"]["line_items"]
    assert client.post("/a2a", json={"id": 1, "method": "message/send", "params": {}}).json()["error"]["code"] == -32602
    assert client.get("/health").status_code == 200 and client.get("/").status_code == 200
