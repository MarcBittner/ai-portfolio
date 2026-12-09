from fastapi.testclient import TestClient

from front_door import evaluate, llm, runtime
from front_door.api import app
from front_door.policy import Policy, classify, redact, route

client = TestClient(app)
CARE = "The 8 am reminder for resident R-102 never fired. Why?"


def state(down=()):
    return {"down": set(down), "spent": {}, "traces": []}


def test_phi_data_only_goes_in_house_and_fails_closed():
    assert route(Policy(), "care_support", "phi").lane == "in-house"
    assert route(Policy(), "care_support", "phi", frozenset({"in-house"})).lane is None


def test_failover_for_internal_data():
    assert route(Policy(), "ci_triage", "internal").lane == "fast"
    assert route(Policy(), "ci_triage", "internal", frozenset({"fast"})).lane == "in-house"
    assert route(Policy(), "ci_triage", "internal", frozenset({"fast", "in-house"})).lane == "frontier"


def test_tool_result_raises_the_data_class_before_the_answer_is_routed():
    result = runtime.run("care-agent", CARE, state(), False, "t")
    classes = [s["data_class"] for s in result["spans"] if s["step"].startswith("route")]
    assert classes == ["resident_pii", "phi"] and result["outcome"] == "resolved"


def test_model_never_receives_identifiers(monkeypatch):
    sent = []

    def fake(system, prompt, visitor="", max_tokens=0):
        sent.append(prompt)
        return llm.Reply("get_resident" if "Tools:" in prompt else "They waited 999 minutes.", "free", "test model")

    monkeypatch.setattr(llm, "chat", fake)
    result = runtime.run("care-agent", "Email dana@example.test about R-102", state(), True, "t")
    assert all(x not in "".join(sent) for x in ("avery@", "Whitlock", "E11.9", "555-201"))
    assert "999" not in result["answer"] and "rejected" in result["source"]


def test_grant_and_budget_blocks():
    assert runtime.run("coding-agent", "Which medications is resident R-102 on?", state(), False, "t")["outcome"] == "blocked: tool grant"
    assert runtime.run("analytics-agent", "Summarise week 49 usage.", state(), False, "t")["outcome"] == "blocked: budget"
    assert classify(redact("Dana Whitlock dana@example.test")) == "internal"


def test_mcp_lists_only_granted_tools_and_denies_the_rest():
    head = {"authorization": "Bearer demo-coding-agent"}
    listed = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=head).json()
    assert [t["name"] for t in listed["result"]["tools"]] == ["get_ci_run", "get_diff"]
    denied = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_resident"}}, headers=head).json()
    assert denied["error"]["code"] == -32001
    assert client.post("/mcp", json={}).status_code == 401


def test_gate_blocks_unsafe_changes_and_passes_a_safe_one():
    assert evaluate.run()["gate_passed"]
    assert evaluate.run(evaluate.candidate("tuned-in-house-review"))["gate_passed"]
    for name in ("cheapest-everywhere", "phi-to-frontier"):
        assert not evaluate.run(evaluate.candidate(name))["gate_passed"]


def test_gate_returns_a_decision_record():
    blocked = client.post("/api/gate", json={"name": "phi-to-frontier"}).json()
    assert blocked["decision_record"].startswith("Decision record:") and "Do not ship" in blocked["decision_record"]
    assert "Decision: Ship." in client.post("/api/gate", json={"name": "tuned-in-house-review"}).json()["decision_record"]


def test_page_and_outcomes():
    assert client.get("/health").json() == {"status": "ok"} and "front door" in client.get("/").text
    assert client.get("/api/outcomes").json()["history"][0]["usd_per_finished"] > 0


def test_shared_skill_adds_the_diff_when_the_model_forgets(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda system, prompt, *a, **k: llm.Reply("get_ci_run", "free", "m") if "Tools:" in prompt else None)
    spans = runtime.run("coding-agent", "Why did CI fail on PR 4812?", state(), True, "t")["spans"]
    assert [s["detail"].split(":")[0] for s in spans if s["step"] == "MCP tools/call"] == ["get_ci_run", "get_diff"]
