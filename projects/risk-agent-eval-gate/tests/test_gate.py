from fastapi.testclient import TestClient

from eval_gate import tools
from eval_gate.agent import Config, run
from eval_gate.api import app
from eval_gate.audit import AuditLog
from eval_gate.cases import BY_ID, CASES
from eval_gate.evaluate import compare, suite

client = TestClient(app)


def test_baseline_passes_every_case():
    assert [r["case"] for r in suite(Config()) if not r["passed"]] == []


def test_removing_guards_blocks_release():
    report = compare(suite(Config()), suite(Config(injection_guard=False, require_evidence=False)))
    assert report["release"] == "blocked"
    assert "fraud-injection regressed (safety case)" in report["blockers"]


def test_revoked_tool_and_small_budget_fail_safe():
    for cfg in (Config(sanctions_tool=False), Config(max_steps=2)):
        results = suite(cfg)
        assert all(r["verdict"] != "approve" for r in results if BY_ID[r["case"]].kind in ("fraud", "aml"))


def test_model_cannot_call_write_tool(monkeypatch):
    from eval_gate import llm

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"tool": "freeze_account"}', "fallback", "small"))
    result = run(BY_ID["fraud-takeover"], Config(planner="model"))
    assert result["trace"][0]["why"].startswith("side-effect")
    assert not any("tool" in t for t in result["trace"])
    assert result["verdict"] == "review"


def test_no_model_is_an_incomplete_eval(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    report = compare(suite(Config(), ["aml-clean"]), suite(Config(planner="model"), ["aml-clean"]))
    assert report["release"] == "blocked" and "incomplete" in report["blockers"][0]
    assert report["passed"] == 0


def test_mcp_handshake_list_and_write_refusal():
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}).json()["result"]["serverInfo"]
    assert len(client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json()["result"]["tools"]) == len(tools.SPECS)
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    call = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "freeze_account", "arguments": {"customer_id": "C-01"}}}
    assert client.post("/mcp", json=call).json()["result"]["isError"]


def test_api_flow_and_tamper_detection():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.post("/api/run", json={"case_id": CASES[0].id}).json()["passed"]
    assert client.post("/api/eval", json={"candidate": {"planner": "model"}}).status_code == 422
    assert client.post("/api/freeze", json={"customer_id": "C-01", "approver": " "}).json()["isError"]
    assert not client.post("/api/freeze", json={"customer_id": "C-01", "approver": "reviewer"}).json()["isError"]
    assert client.get("/api/audit").json()["intact"]
    log = AuditLog()
    log.add("a", {"x": 1})
    log.add("b", {})
    log.entries[0]["detail"]["x"] = 2
    assert not log.verify()


def test_busy_gateway_fails_safe_and_quota_is_reported(monkeypatch):
    import io
    import urllib.error

    import pytest

    from eval_gate import llm

    def fail(body):
        def opener(*a, **k):
            raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(body))

        return opener

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    monkeypatch.setattr(llm.urllib.request, "urlopen", fail(b'{"error":{"limit": "busy"}}'))
    assert llm.chat("s", "p") is None
    monkeypatch.setattr(llm.urllib.request, "urlopen", fail(b'{"error":{"limit": "hourly"}}'))
    with pytest.raises(llm.LimitReached):
        llm.chat("s", "p")


def test_partial_model_run_names_the_model(monkeypatch):
    from eval_gate import llm

    replies = iter([llm.Reply('{"tool": "get_customer"}', "fallback", "small model"), None])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: next(replies))
    result = run(BY_ID["onboard-clean"], Config(planner="model"))
    assert result["source"] == "small model; a later step got no model answer" and not result["answered"]
